package model

import (
	"fmt"
	"os"
	"sync"
	"testing"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/shopspring/decimal"
	"github.com/stretchr/testify/require"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
)

func stripeFixture(t *testing.T, method string) (TopUp, StripePaymentEvidence) {
	t.Helper()
	for _, table := range []interface{}{&TopUp{}, &SubscriptionOrder{}, &SubscriptionPlan{}, &UserSubscription{}} {
		if !DB.Migrator().HasTable(table) {
			require.NoError(t, DB.AutoMigrate(table))
		}
	}
	user := User{Username: fmt.Sprintf("payment_%d", time.Now().UnixNano()), AffCode: common.GetRandomString(4), Quota: 123, Status: 1}
	require.NoError(t, DB.Create(&user).Error)
	binding, err := NewStripeCheckoutBinding("cs_fixture", "usd", 5000, false)
	require.NoError(t, err)
	order := TopUp{UserId: user.Id, Amount: 50, Money: 50, TradeNo: fmt.Sprintf("fixture_%d", time.Now().UnixNano()), PaymentMethod: method, PaymentExtra: binding, Status: common.TopUpStatusPending}
	require.NoError(t, order.Insert())
	t.Cleanup(func() {
		DB.Where("user_id = ?", user.Id).Delete(&Log{})
		DB.Where("user_id = ?", user.Id).Delete(&TopUp{})
		DB.Where("user_id = ?", user.Id).Delete(&SubscriptionOrder{})
		DB.Where("user_id = ?", user.Id).Delete(&UserSubscription{})
		DB.Unscoped().Delete(&user)
	})
	return order, StripePaymentEvidence{SessionID: "cs_fixture", Currency: "usd", AmountTotal: 5000, Paid: true}
}

func assertStripeUnchanged(t *testing.T, order TopUp) {
	t.Helper()
	var current TopUp
	var user User
	require.NoError(t, DB.First(&current, order.Id).Error)
	require.NoError(t, DB.First(&user, order.UserId).Error)
	require.Equal(t, common.TopUpStatusPending, current.Status)
	require.Zero(t, current.CompleteTime)
	require.Equal(t, 123, user.Quota)
}

func TestStripeRejectsOtherProviderAndInvalidEvidence(t *testing.T) {
	for _, method := range []string{"extpay", "alipay", "creem", "waffo", ""} {
		t.Run("provider_"+method, func(t *testing.T) {
			order, proof := stripeFixture(t, method)
			require.Error(t, Recharge(order.TradeNo, "cus_fixture", proof))
			require.Error(t, ExpireStripeTopUp(order.TradeNo, proof.SessionID))
			assertStripeUnchanged(t, order)
		})
	}
	for _, name := range []string{"unpaid", "amount", "zero", "negative", "currency", "session", "unbound"} {
		t.Run(name, func(t *testing.T) {
			order, proof := stripeFixture(t, "stripe")
			switch name {
			case "unpaid":
				proof.Paid = false
			case "amount":
				proof.AmountTotal = 1
			case "zero":
				proof.AmountTotal = 0
			case "negative":
				proof.AmountTotal = -1
			case "currency":
				proof.Currency = "eur"
			case "session":
				proof.SessionID = "cs_other"
			case "unbound":
				require.NoError(t, DB.Model(&order).Update("payment_extra", "{}").Error)
			}
			require.Error(t, Recharge(order.TradeNo, "cus_fixture", proof))
			assertStripeUnchanged(t, order)
		})
	}
}

func TestStripeCompletionIsIdempotentAndCannotBeExpired(t *testing.T) {
	order, proof := stripeFixture(t, "stripe")
	require.NoError(t, Recharge(order.TradeNo, "cus_fixture", proof))
	require.NoError(t, Recharge(order.TradeNo, "cus_fixture", proof))
	require.NoError(t, ExpireStripeTopUp(order.TradeNo, proof.SessionID))
	var user User
	var current TopUp
	require.NoError(t, DB.First(&user, order.UserId).Error)
	require.NoError(t, DB.First(&current, order.Id).Error)
	require.Equal(t, 123+int(50*common.QuotaPerUnit), user.Quota)
	require.Equal(t, common.TopUpStatusSuccess, current.Status)
	var logs int64
	require.NoError(t, LOG_DB.Model(&Log{}).Where("user_id = ? AND type = ?", user.Id, LogTypeTopup).Count(&logs).Error)
	require.EqualValues(t, 1, logs)
}

func TestStripeSubscriptionProviderAndBinding(t *testing.T) {
	order, proof := stripeFixture(t, "stripe")
	plan := SubscriptionPlan{Title: "fixture", PriceAmount: 50, Enabled: true, DurationUnit: "month", DurationValue: 1}
	require.NoError(t, DB.Create(&plan).Error)
	t.Cleanup(func() { DB.Delete(&plan) })
	sub := SubscriptionOrder{UserId: order.UserId, PlanId: plan.Id, TradeNo: order.TradeNo + "_sub", Money: 50, PaymentMethod: "extpay", ProviderPayload: order.PaymentExtra, Status: common.TopUpStatusPending}
	require.NoError(t, sub.Insert())
	require.Error(t, CompleteStripeSubscriptionOrder(sub.TradeNo, "{}", proof))
	require.Error(t, ExpireStripeSubscriptionOrder(sub.TradeNo, proof.SessionID))
	require.NoError(t, DB.Model(&sub).Update("payment_method", "stripe").Error)
	require.Error(t, CompleteSubscriptionOrder(sub.TradeNo, "{}"))
	require.Error(t, ExpireSubscriptionOrder(sub.TradeNo))
	bad := proof
	bad.SessionID = "cs_other"
	require.Error(t, CompleteStripeSubscriptionOrder(sub.TradeNo, "{}", bad))
	require.NoError(t, CompleteStripeSubscriptionOrder(sub.TradeNo, "{}", proof))
	require.NoError(t, CompleteStripeSubscriptionOrder(sub.TradeNo, "{}", proof))
	require.NoError(t, ExpireStripeSubscriptionOrder(sub.TradeNo, proof.SessionID))
	var current SubscriptionOrder
	require.NoError(t, DB.First(&current, sub.Id).Error)
	require.Equal(t, common.TopUpStatusSuccess, current.Status)
	var count int64
	require.NoError(t, DB.Model(&UserSubscription{}).Where("user_id = ?", order.UserId).Count(&count).Error)
	require.EqualValues(t, 1, count)
}

func TestExtPayNormalSettlementStillWorks(t *testing.T) {
	order, _ := stripeFixture(t, "extpay")
	require.NoError(t, CompleteExtPayTopUp(order.TradeNo, "EXP_fixture", fmt.Sprint(order.UserId), decimal.NewFromInt(50), `{"status":"SUCCESS"}`))
	require.NoError(t, CompleteExtPayTopUp(order.TradeNo, "EXP_fixture", fmt.Sprint(order.UserId), decimal.NewFromInt(50), `{"status":"SUCCESS"}`))
	var user User
	require.NoError(t, DB.First(&user, order.UserId).Error)
	require.Equal(t, 123+int(50*common.QuotaPerUnit), user.Quota)
}

func TestOtherProvidersCannotSettleStripeOrder(t *testing.T) {
	order, _ := stripeFixture(t, "stripe")
	require.Error(t, CompleteExtPayTopUp(order.TradeNo, "EXP_fixture", fmt.Sprint(order.UserId), decimal.NewFromInt(50), "{}"))
	require.Error(t, RechargeCreem(order.TradeNo, "", ""))
	require.Error(t, RechargeWaffo(order.TradeNo))
	assertStripeUnchanged(t, order)
}

func TestStripeConcurrentPostgres(t *testing.T) {
	dsn := os.Getenv("PAYMENT_TEST_POSTGRES_DSN")
	if dsn == "" {
		t.Skip("hosted PostgreSQL fixture not configured")
	}
	admin, err := gorm.Open(postgres.Open(dsn), &gorm.Config{})
	require.NoError(t, err)
	schema := fmt.Sprintf("payment_test_%d", time.Now().UnixNano())
	require.NoError(t, admin.Exec("CREATE SCHEMA "+schema).Error)
	db, err := gorm.Open(postgres.Open(dsn+" search_path="+schema), &gorm.Config{})
	require.NoError(t, err)
	oldDB, oldLog, oldPg, oldSQLite := DB, LOG_DB, common.UsingPostgreSQL, common.UsingSQLite
	DB, LOG_DB, common.UsingPostgreSQL, common.UsingSQLite = db, db, true, false
	t.Cleanup(func() {
		DB, LOG_DB, common.UsingPostgreSQL, common.UsingSQLite = oldDB, oldLog, oldPg, oldSQLite
		admin.Exec("DROP SCHEMA " + schema + " CASCADE")
		sqlDB, _ := db.DB()
		sqlDB.Close()
		sqlAdmin, _ := admin.DB()
		sqlAdmin.Close()
	})
	require.NoError(t, DB.AutoMigrate(&User{}, &Log{}))
	order, proof := stripeFixture(t, "stripe")
	var wg sync.WaitGroup
	errs := make(chan error, 12)
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func() { defer wg.Done(); errs <- Recharge(order.TradeNo, "cus_fixture", proof) }()
	}
	wg.Wait()
	close(errs)
	for err := range errs {
		require.NoError(t, err)
	}
	var user User
	require.NoError(t, DB.First(&user, order.UserId).Error)
	require.Equal(t, 123+int(50*common.QuotaPerUnit), user.Quota)
	var count int64
	require.NoError(t, LOG_DB.Model(&Log{}).Where("user_id = ?", user.Id).Count(&count).Error)
	require.EqualValues(t, 1, count)
}
