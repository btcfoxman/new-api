package model

import (
	"fmt"
	"os"
	"sync"
	"testing"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/dto"
	"github.com/stretchr/testify/require"
	"gorm.io/driver/postgres"
	"gorm.io/gorm"
)

func TestReferenceSettlementConcurrentPostgres(t *testing.T) {
	dsn := os.Getenv("PAYMENT_TEST_POSTGRES_DSN")
	if dsn == "" {
		t.Skip("hosted PostgreSQL fixture not configured")
	}
	admin, err := gorm.Open(postgres.Open(dsn), &gorm.Config{})
	require.NoError(t, err)
	schema := fmt.Sprintf("reference_test_%d", time.Now().UnixNano())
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
	require.NoError(t, DB.AutoMigrate(&User{}, &Token{}, &Channel{}, &Task{}, &TaskVideoSettlement{}))
	user := User{Username: "reference-fixture", Quota: 8100, UsedQuota: 1900, Status: common.UserStatusEnabled}
	require.NoError(t, DB.Create(&user).Error)
	token := Token{UserId: user.Id, Key: "reference-fixture-key", RemainQuota: 8100, UsedQuota: 1900}
	require.NoError(t, DB.Create(&token).Error)
	channel := Channel{Name: "reference-fixture", Key: "reference-key", UsedQuota: 1900}
	require.NoError(t, DB.Create(&channel).Error)
	task := Task{TaskID: "reference-task", Status: TaskStatusInProgress, UserId: user.Id, ChannelId: channel.Id, Quota: 1900,
		PrivateData: TaskPrivateData{TokenId: token.Id, BillingSource: "wallet",
			BillingContext: &TaskBillingContext{ReferenceVideo: &dto.TaskReferenceBilling{OutputSeconds: 4, HasReference: true, QuotaPerSecond: 100}}}}
	require.NoError(t, task.Insert())
	var wg sync.WaitGroup
	errs := make(chan error, 12)
	wins := make(chan bool, 12)
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			stale := task
			stale.Status = TaskStatusSuccess
			won, err := SettleTaskVideoUsage(&stale, 650, 2.5, "verified")
			errs <- err
			wins <- won
		}()
	}
	wg.Wait()
	close(errs)
	close(wins)
	for err := range errs {
		require.NoError(t, err)
	}
	wonCount := 0
	for won := range wins {
		if won {
			wonCount++
		}
	}
	require.Equal(t, 1, wonCount)
	require.NoError(t, DB.First(&user, user.Id).Error)
	require.NoError(t, DB.First(&token, token.Id).Error)
	require.NoError(t, DB.First(&channel, channel.Id).Error)
	require.Equal(t, 9350, user.Quota)
	require.Equal(t, 650, user.UsedQuota)
	require.Equal(t, 9350, token.RemainQuota)
	require.Equal(t, 650, token.UsedQuota)
	require.Equal(t, int64(650), channel.UsedQuota)
	var count int64
	require.NoError(t, DB.Model(&TaskVideoSettlement{}).Count(&count).Error)
	require.EqualValues(t, 1, count)
}
