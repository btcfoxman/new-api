package model

import (
	"errors"
	"fmt"

	"github.com/QuantumNous/new-api/common"
	"gorm.io/gorm"
	"gorm.io/gorm/clause"
)

// One durable settlement per task. The unique insert and every balance update
// commit together, so a repeated poll or restart cannot charge twice.
type TaskVideoSettlement struct {
	TaskID       int64 `gorm:"primaryKey;autoIncrement:false"`
	PreQuota     int
	FinalQuota   int
	InputSeconds float64
	Source       string `gorm:"type:varchar(32)"`
	CreatedAt    int64
}

func SettleTaskVideoUsage(task *Task, actual int, seconds float64, source string) (bool, error) {
	if task.ID <= 0 || actual < 0 {
		return false, fmt.Errorf("invalid task billing settlement")
	}
	won := false
	var tokenKey string
	var settled TaskVideoSettlement
	err := DB.Transaction(func(tx *gorm.DB) error {
		var current Task
		if err := tx.Clauses(clause.Locking{Strength: "UPDATE"}).First(&current, task.ID).Error; err != nil {
			return err
		}
		if err := tx.First(&settled, "task_id = ?", task.ID).Error; err == nil {
			return nil
		} else if !errors.Is(err, gorm.ErrRecordNotFound) {
			return err
		}
		if current.Status == TaskStatusFailure || current.PrivateData.Refunded {
			return fmt.Errorf("task already failed or refunded")
		}
		settled = TaskVideoSettlement{TaskID: task.ID, PreQuota: current.Quota, FinalQuota: actual, InputSeconds: seconds, Source: source, CreatedAt: common.GetTimestamp()}
		claim := tx.Clauses(clause.OnConflict{DoNothing: true}).Create(&settled)
		if claim.Error != nil {
			return claim.Error
		}
		if claim.RowsAffected == 0 {
			return tx.First(&settled, "task_id = ?", task.ID).Error
		}
		delta := actual - current.Quota
		if current.PrivateData.BillingSource == "subscription" && current.PrivateData.SubscriptionId > 0 {
			var sub UserSubscription
			if err := tx.Clauses(clause.Locking{Strength: "UPDATE"}).First(&sub, current.PrivateData.SubscriptionId).Error; err != nil {
				return err
			}
			used := sub.AmountUsed + int64(delta)
			if used < 0 {
				used = 0
			}
			if sub.AmountTotal > 0 && used > sub.AmountTotal {
				return fmt.Errorf("subscription quota insufficient for verified usage")
			}
			if err := tx.Model(&sub).Update("amount_used", used).Error; err != nil {
				return err
			}
		} else if err := tx.Model(&User{}).Where("id = ?", current.UserId).Update("quota", gorm.Expr("quota - ?", delta)).Error; err != nil {
			return err
		}
		if current.PrivateData.TokenId > 0 {
			var token Token
			err := tx.Unscoped().Clauses(clause.Locking{Strength: "UPDATE"}).First(&token, current.PrivateData.TokenId).Error
			if err != nil && !errors.Is(err, gorm.ErrRecordNotFound) {
				return err
			}
			if err == nil {
				tokenKey = token.Key
				changes := map[string]any{"used_quota": gorm.Expr("used_quota + ?", delta)}
				if !token.UnlimitedQuota {
					changes["remain_quota"] = gorm.Expr("remain_quota - ?", delta)
				}
				if err := tx.Unscoped().Model(&token).Updates(changes).Error; err != nil {
					return err
				}
			}
		}
		if err := tx.Model(&User{}).Where("id = ?", current.UserId).Update("used_quota", gorm.Expr("used_quota + ?", delta)).Error; err != nil {
			return err
		}
		if err := tx.Model(&Channel{}).Where("id = ?", current.ChannelId).Update("used_quota", gorm.Expr("used_quota + ?", delta)).Error; err != nil {
			return err
		}
		// Commit terminal state with the charge. A competing failure poll may
		// not refund a stale precharge after this successful settlement.
		task.Quota = actual
		if err := tx.Model(&current).Select("status", "progress", "finish_time", "quota", "data", "private_data", "updated_at").Updates(task).Error; err != nil {
			return err
		}
		won = true
		return nil
	})
	if err != nil {
		return false, err
	}
	task.Quota = settled.FinalQuota
	if won {
		_ = invalidateUserCache(task.UserId)
		if common.RedisEnabled && tokenKey != "" {
			_ = cacheDeleteToken(tokenKey)
		}
	}
	return won, nil
}
