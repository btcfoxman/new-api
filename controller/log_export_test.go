package controller

import (
	"encoding/csv"
	"net/http"
	"net/http/httptest"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/model"
	"github.com/gin-gonic/gin"
	"github.com/glebarez/sqlite"
	"github.com/stretchr/testify/require"
	"gorm.io/gorm"
)

func TestRequestLogExportMonth(t *testing.T) {
	for _, dates := range [][2]string{
		{"2024-01-31", "2024-02-29"},
		{"2025-01-31", "2025-02-28"},
		{"2025-02-01", "2025-03-01"},
		{"2025-12-01", "2026-01-01"},
		{"2026-03-31", "2026-04-30"},
	} {
		start, err := time.Parse(time.RFC3339, dates[0]+"T00:12:34+08:00")
		require.NoError(t, err)
		end, err := time.Parse(time.RFC3339, dates[1]+"T00:12:34+08:00")
		require.NoError(t, err)
		require.True(t, validLogExportRange(start.Unix(), end.Unix()), dates[0])
		require.False(t, validLogExportRange(start.Unix(), end.Unix()+1), dates[0])
	}
}

func runLogExport(handler gin.HandlerFunc, query string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	router := gin.New()
	router.GET("/", func(c *gin.Context) {
		c.Set("id", 7)
		handler(c)
	})
	router.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/?"+query, nil))
	return w
}

func TestRequestLogExportInvalidFilters(t *testing.T) {
	for _, query := range []string{
		"", "start_timestamp=123", "end_timestamp=123",
		"start_timestamp=123&end_timestamp=122",
		"start_timestamp=x&end_timestamp=123",
		"start_timestamp=123&end_timestamp=99999999",
		"start_timestamp=123&end_timestamp=124&type=1",
	} {
		for _, handler := range []gin.HandlerFunc{ExportAllRequestLogs, ExportUserRequestLogs} {
			w := runLogExport(handler, query)
			require.Contains(t, w.Body.String(), "\"success\":false")
			require.Empty(t, w.Header().Get("Content-Disposition"))
		}
	}
}

func setupLogExportDB(t *testing.T) *gorm.DB {
	t.Helper()
	db, err := gorm.Open(sqlite.Open(":memory:"), &gorm.Config{})
	require.NoError(t, err)
	sqlDB, err := db.DB()
	require.NoError(t, err)
	t.Cleanup(func() { _ = sqlDB.Close() })
	sqlDB.SetMaxOpenConns(1)
	require.NoError(t, db.AutoMigrate(&model.Log{}, &model.Option{}))
	require.NoError(t, db.Exec("CREATE TABLE channels (id INTEGER PRIMARY KEY, name TEXT)").Error)
	require.NoError(t, db.Exec("INSERT INTO channels VALUES (10, 'private-channel')").Error)
	oldDB, oldLogs, oldCache := model.DB, model.LOG_DB, common.MemoryCacheEnabled
	model.DB, model.LOG_DB, common.MemoryCacheEnabled = db, db, false
	t.Cleanup(func() {
		model.DB, model.LOG_DB, common.MemoryCacheEnabled = oldDB, oldLogs, oldCache
	})
	return db
}

func TestRequestLogArchive(t *testing.T) {
	db := setupLogExportDB(t)
	const past = "start_timestamp=1796054398&end_timestamp=1796054399&user_id=8"
	const mixed = "start_timestamp=1796054399&end_timestamp=1796054400"
	const live = "start_timestamp=1796054400&end_timestamp=1796054401"
	require.NoError(t, db.Create(&model.Option{Key: "User_Req_Log_8", Value: "https://example.com/other.csv"}).Error)
	require.Equal(t, http.StatusNoContent, runLogExport(ExportUserRequestLogs, past).Code)
	option := model.Option{Key: "User_Req_Log_7", Value: "https://example.com/archive.csv?v=1&n=2"}
	require.NoError(t, db.Create(&option).Error)
	w := runLogExport(ExportUserRequestLogs, past)
	require.JSONEq(t, `{"success":true,"data":{"archive_url":"https://example.com/archive.csv?v=1&n=2"},"message":""}`, w.Body.String())
	require.Contains(t, w.Header().Get("Cache-Control"), "no-store")
	require.Equal(t, http.StatusNoContent, runLogExport(ExportAllRequestLogs, past).Code)
	require.Equal(t, http.StatusNoContent, runLogExport(ExportUserRequestLogs, live).Code)
	require.Contains(t, runLogExport(ExportUserRequestLogs, mixed).Body.String(), "log_archive_split")
	for _, link := range []string{"javascript:alert(1)", "https://user@example.org/x", "invalid"} {
		require.NoError(t, db.Model(&option).Update("value", link).Error)
		require.NotContains(t, runLogExport(ExportUserRequestLogs, past).Body.String(), "archive_url")
	}
	require.NoError(t, db.Delete(&option).Error)
	require.Equal(t, http.StatusNoContent, runLogExport(ExportUserRequestLogs, past).Code)
}

func TestRequestLogExportScopeAndPagination(t *testing.T) {
	db := setupLogExportDB(t)

	logs := []model.Log{
		{UserId: 7, CreatedAt: 100, Type: model.LogTypeTopup, Content: "topup"},
		{UserId: 7, CreatedAt: 101, Type: model.LogTypeManage, Content: "manage"},
		{UserId: 7, CreatedAt: 102, Type: model.LogTypeSystem, Content: "system"},
		{UserId: 7, CreatedAt: 99, Type: model.LogTypeConsume, Content: "before"},
		{UserId: 7, CreatedAt: 103, Type: model.LogTypeConsume, Content: "after"},
		{UserId: 8, CreatedAt: 101, Type: model.LogTypeError, Username: "alice", ChannelId: 10, RequestId: "other-user"},
		{UserId: 7, CreatedAt: 100, Type: model.LogTypeRefund, Other: "{\"task_id\":\"task-1\"}"},
		{UserId: 7, CreatedAt: 102, Type: model.LogTypeError, RequestId: "failed", Content: "a,\"b\"\n中文"},
	}
	for i := 0; i < 1001; i++ {
		logs = append(logs, model.Log{UserId: 7, Username: "bob", ChannelId: 10, CreatedAt: 101,
			Type: model.LogTypeConsume, ModelName: "m_v1", TokenName: " \t=1+1", Group: "g&b",
			RequestId: strconv.Itoa(i), Other: "{\"admin_info\":\"secret\",\"stream_status\":\"internal\"}"})
	}
	require.NoError(t, db.CreateInBatches(logs, 30).Error)
	const query = "start_timestamp=100&end_timestamp=102"
	read := func(handler gin.HandlerFunc, params string) [][]string {
		t.Helper()
		w := runLogExport(handler, query+params)
		require.Contains(t, w.Header().Get("Content-Type"), "text/csv")
		require.True(t, strings.HasPrefix(w.Body.String(), "\uFEFF"))
		rows, err := csv.NewReader(strings.NewReader(strings.TrimPrefix(w.Body.String(), "\uFEFF"))).ReadAll()
		require.NoError(t, err)
		return rows
	}
	rows := read(ExportUserRequestLogs, "&user_id=8&username=alice&channel=123&page_size=1")
	require.Len(t, rows, 1004)
	require.Len(t, rows[0], 15)
	for i := 0; i < 1001; i++ {
		require.Equal(t, strconv.Itoa(1000-i), rows[i+1][1])
	}
	require.Equal(t, "' \t=1+1", rows[1][4])
	require.Equal(t, "a,\"b\"\n中文", rows[1002][14])
	require.Equal(t, "task-1", rows[1003][2])
	require.NotContains(t, strings.Join(rows[1], ","), "secret")
	require.NotContains(t, strings.Join(rows[1], ","), "private-channel")
	require.Len(t, read(ExportUserRequestLogs, "&type=2&model_name=m_v1&group=g%26b&request_id=123"), 2)
	require.Len(t, read(ExportUserRequestLogs, "&type=5"), 2)
	admin := read(ExportAllRequestLogs, "&username=alice&channel=10")
	require.Len(t, admin, 2)
	require.Equal(t, "other-user", admin[1][1])
	require.Equal(t, []string{"8", "alice", "10", "private-channel"}, admin[1][15:])
	require.Equal(t, http.StatusNoContent, runLogExport(ExportAllRequestLogs, query+"&channel=11").Code)

	// The shared filter must preserve list pagination and user redaction.
	page, total, err := (model.LogFilter{UserID: 7, Start: 100, End: 102, Type: model.LogTypeConsume}).List(1, 2)
	require.NoError(t, err)
	require.EqualValues(t, 1001, total)
	require.Len(t, page, 2)
	require.Equal(t, "999", page[0].RequestId)
	require.Equal(t, 2, page[0].Id)
	require.NotContains(t, page[0].Other, "secret")
}
