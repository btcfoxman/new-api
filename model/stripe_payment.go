package model

import (
	"errors"
	"strings"

	"github.com/QuantumNous/new-api/common"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
)

// StripeCheckoutBinding is saved from the server's checkout creation response,
// never from a client or a webhook. Existing unbound orders fail closed.
type StripeCheckoutBinding struct {
	SessionID      string `json:"stripe_session_id"`
	Currency       string `json:"stripe_currency"`
	AmountTotal    int64  `json:"stripe_amount_total"`
	AllowDiscounts bool   `json:"stripe_allow_discounts"`
	Receipt        string `json:"stripe_receipt,omitempty"`
}

type StripePaymentEvidence struct {
	SessionID   string
	Currency    string
	AmountTotal int64
	Paid        bool
}

func NewStripeCheckoutBinding(id, currency string, amount int64, discounts bool) (string, error) {
	if strings.TrimSpace(id) == "" || strings.TrimSpace(currency) == "" || amount <= 0 {
		return "", errors.New("invalid Stripe checkout binding")
	}
	raw, err := common.Marshal(StripeCheckoutBinding{SessionID: id, Currency: strings.ToLower(currency), AmountTotal: amount, AllowDiscounts: discounts})
	return string(raw), err
}

func CompleteStripeSubscriptionOrder(reference, receipt string, proof StripePaymentEvidence) error {
	return completeSubscriptionOrder(reference, "", func(order *SubscriptionOrder) error {
		if order.PaymentMethod != "stripe" {
			return errors.New("payment provider mismatch")
		}
		if err := validateStripePayment(order.ProviderPayload, proof); err != nil {
			return err
		}
		binding, err := validateStripeBinding(order.ProviderPayload, proof.SessionID)
		if err != nil {
			return err
		}
		binding.Receipt = receipt
		raw, err := common.Marshal(binding)
		if err != nil {
			return err
		}
		order.ProviderPayload = string(raw)
		return nil
	})
}

func ExpireStripeSubscriptionOrder(reference, sessionID string) error {
	return expireSubscriptionOrder(reference, func(order *SubscriptionOrder) error {
		if order.PaymentMethod != "stripe" {
			return errors.New("payment provider mismatch")
		}
		_, err := validateStripeBinding(order.ProviderPayload, sessionID)
		return err
	})
}

func validateStripeBinding(raw, sessionID string) (*StripeCheckoutBinding, error) {
	var binding StripeCheckoutBinding
	if common.UnmarshalJsonStr(raw, &binding) != nil || binding.SessionID == "" ||
		sessionID == "" || binding.SessionID != sessionID || binding.AmountTotal <= 0 || binding.Currency == "" {
		return nil, errors.New("Stripe checkout binding mismatch")
	}
	return &binding, nil
}

func validateStripePayment(raw string, proof StripePaymentEvidence) error {
	binding, err := validateStripeBinding(raw, proof.SessionID)
	if err != nil {
		return err
	}
	if !proof.Paid || proof.AmountTotal <= 0 || !strings.EqualFold(binding.Currency, proof.Currency) {
		return errors.New("Stripe payment is unpaid or has an invalid amount/currency")
	}
	if proof.AmountTotal != binding.AmountTotal &&
		!(binding.AllowDiscounts && proof.AmountTotal < binding.AmountTotal) {
		return errors.New("Stripe payment amount mismatch")
	}
	return nil
}

// Expiration cannot change a different payment provider's order or revert a
// successful payment, even when it races a completion in another process.
func ExpireStripeTopUp(reference, sessionID string) error {
	return DB.Transaction(func(tx *gorm.DB) error {
		var topup TopUp
		if err := tx.Clauses(clause.Locking{Strength: "UPDATE"}).Where("trade_no = ?", reference).First(&topup).Error; err != nil {
			return err
		}
		if topup.PaymentMethod != "stripe" {
			return errors.New("payment provider mismatch")
		}
		if _, err := validateStripeBinding(topup.PaymentExtra, sessionID); err != nil {
			return err
		}
		return tx.Model(&TopUp{}).Where("id = ? AND status = ? AND payment_method = ?", topup.Id, common.TopUpStatusPending, "stripe").
			Update("status", common.TopUpStatusExpired).Error
	})
}
