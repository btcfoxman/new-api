package controller

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/model"
	"github.com/QuantumNous/new-api/setting"
	"github.com/gin-gonic/gin"
	"github.com/glebarez/sqlite"
	"github.com/stretchr/testify/require"
	"gorm.io/gorm"
)

func stripeSecurityFixture(t *testing.T, method string) (*gin.Engine, model.TopUp) {
	t.Helper()
	oldDB, oldLog := model.DB, model.LOG_DB
	oldPg, oldSQLite, oldRedis := common.UsingPostgreSQL, common.UsingSQLite, common.RedisEnabled
	oldKey, oldSecret := setting.StripeApiSecret, setting.StripeWebhookSecret
	db, err := gorm.Open(sqlite.Open(":memory:"), &gorm.Config{})
	require.NoError(t, err)
	sqlDB, err := db.DB()
	require.NoError(t, err)
	sqlDB.SetMaxOpenConns(1)
	model.DB, model.LOG_DB = db, db
	common.UsingPostgreSQL, common.UsingSQLite, common.RedisEnabled = false, true, false
	setting.StripeApiSecret, setting.StripeWebhookSecret = "sk_test_fixture", "whsec_fixture"
	t.Cleanup(func() {
		model.DB, model.LOG_DB = oldDB, oldLog
		common.UsingPostgreSQL, common.UsingSQLite, common.RedisEnabled = oldPg, oldSQLite, oldRedis
		setting.StripeApiSecret, setting.StripeWebhookSecret = oldKey, oldSecret
		sqlDB.Close()
	})
	require.NoError(t, db.AutoMigrate(&model.User{}, &model.TopUp{}, &model.SubscriptionOrder{}, &model.Log{}))
	user := model.User{Username: "payment_fixture", Quota: 10, Status: 1}
	require.NoError(t, db.Create(&user).Error)
	binding, err := model.NewStripeCheckoutBinding("cs_fixture", "usd", 5000, false)
	require.NoError(t, err)
	order := model.TopUp{UserId: user.Id, TradeNo: "fixture-order", PaymentMethod: method, PaymentExtra: binding, Amount: 50, Money: 50, Status: common.TopUpStatusPending}
	require.NoError(t, order.Insert())
	router := gin.New()
	router.POST("/webhook", StripeWebhook)
	return router, order
}

func signedStripeRequest(t *testing.T, router *gin.Engine, secret, eventType string, changes map[string]interface{}) int {
	t.Helper()
	object := map[string]interface{}{"id": "cs_fixture", "object": "checkout.session", "client_reference_id": "fixture-order", "status": "complete", "payment_status": "paid", "currency": "usd", "amount_total": 5000, "customer": "cus_fixture"}
	for k, v := range changes {
		object[k] = v
	}
	payload, err := common.Marshal(map[string]interface{}{"id": "evt_fixture", "object": "event", "type": eventType, "data": map[string]interface{}{"object": object}})
	require.NoError(t, err)
	ts := fmt.Sprint(time.Now().Unix())
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(ts + "."))
	mac.Write(payload)
	r := httptest.NewRequest(http.MethodPost, "/webhook", bytes.NewReader(payload))
	r.Header.Set("Stripe-Signature", "t="+ts+",v1="+hex.EncodeToString(mac.Sum(nil)))
	r.Header.Set("Content-Type", "application/json")
	w := httptest.NewRecorder()
	router.ServeHTTP(w, r)
	return w.Code
}

func TestStripeWebhookBlocksEmptyConfigurationAndCrossProvider(t *testing.T) {
	for _, name := range []string{"empty_secret", "whitespace_secret", "missing_api_key", "cross_provider", "wrong_signature", "unpaid", "wrong_amount", "wrong_currency", "wrong_session", "expired_cross_provider"} {
		t.Run(name, func(t *testing.T) {
			method := "stripe"
			if name == "cross_provider" || name == "expired_cross_provider" {
				method = "extpay"
			}
			router, order := stripeSecurityFixture(t, method)
			secret, eventType := "whsec_fixture", "checkout.session.completed"
			changes := map[string]interface{}{}
			expected := http.StatusBadRequest
			switch name {
			case "empty_secret":
				setting.StripeWebhookSecret = ""
				secret = ""
				expected = 503
			case "whitespace_secret":
				setting.StripeWebhookSecret = " \t"
				secret = " \t"
				expected = 503
			case "missing_api_key":
				setting.StripeApiSecret = ""
				expected = 503
			case "wrong_signature":
				secret = "wrong"
			case "unpaid":
				changes["payment_status"] = "unpaid"
			case "wrong_amount":
				changes["amount_total"] = 1
			case "wrong_currency":
				changes["currency"] = "eur"
			case "wrong_session":
				changes["id"] = "cs_other"
			case "expired_cross_provider":
				eventType = "checkout.session.expired"
				changes["status"] = "expired"
			}
			require.Equal(t, expected, signedStripeRequest(t, router, secret, eventType, changes))
			var current model.TopUp
			var user model.User
			require.NoError(t, model.DB.First(&current, order.Id).Error)
			require.NoError(t, model.DB.First(&user, order.UserId).Error)
			require.Equal(t, common.TopUpStatusPending, current.Status)
			require.Equal(t, 10, user.Quota)
		})
	}
}

func TestStripeWebhookValidPaymentReplayAndLateExpiration(t *testing.T) {
	router, order := stripeSecurityFixture(t, "stripe")
	for i := 0; i < 2; i++ {
		require.Equal(t, 200, signedStripeRequest(t, router, "whsec_fixture", "checkout.session.completed", nil))
	}
	require.Equal(t, 200, signedStripeRequest(t, router, "whsec_fixture", "checkout.session.expired", map[string]interface{}{"status": "expired"}))
	var user model.User
	var current model.TopUp
	require.NoError(t, model.DB.First(&user, order.UserId).Error)
	require.NoError(t, model.DB.First(&current, order.Id).Error)
	require.Equal(t, 10+int(50*common.QuotaPerUnit), user.Quota)
	require.Equal(t, common.TopUpStatusSuccess, current.Status)
}

func TestStripeWebhookBoundsPayload(t *testing.T) {
	router, _ := stripeSecurityFixture(t, "stripe")
	r := httptest.NewRequest(http.MethodPost, "/webhook", strings.NewReader(strings.Repeat("x", (1<<20)+1)))
	w := httptest.NewRecorder()
	router.ServeHTTP(w, r)
	require.Equal(t, http.StatusBadRequest, w.Code)
}

func TestCreemTestModeNeverBypassesSignature(t *testing.T) {
	old := setting.CreemTestMode
	setting.CreemTestMode = true
	t.Cleanup(func() { setting.CreemTestMode = old })
	require.False(t, verifyCreemSignature("{}", "", ""))
	require.False(t, verifyCreemSignature("{}", generateCreemSignature("{}", ""), ""))
	require.True(t, verifyCreemSignature("{}", generateCreemSignature("{}", "fixture"), "fixture"))
}
