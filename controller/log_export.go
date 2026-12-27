package controller

import (
	"encoding/csv"
	"fmt"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
	"unicode"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/model"
	"github.com/gin-gonic/gin"
)

var logExportZone = time.FixedZone("UTC+8", 8*60*60)

// The December retention run archived everything strictly before this instant.
var logArchiveCutoff = time.Date(2026, time.December, 1, 0, 0, 0, 0, logExportZone).Unix()

func serveLogArchive(c *gin.Context, filter model.LogFilter) bool {
	if filter.Admin || filter.UserID <= 0 || filter.Start >= logArchiveCutoff {
		return false
	}
	link, err := model.RequestLogArchive(c.Request.Context(), filter.UserID)
	if err != nil {
		common.ApiErrorMsg(c, "导出日志失败")
		return true
	}
	if link == "" {
		return false
	}
	if filter.End >= logArchiveCutoff {
		c.JSON(http.StatusOK, gin.H{
			"success": false, "code": "log_archive_split",
			"message": "请以 2026 年 12 月 1 日 00:00（UTC+8）为界分两次导出",
		})
		return true
	}
	u, err := url.Parse(link)
	if err != nil || u.Scheme != "https" || u.Hostname() == "" || u.User != nil || strings.Contains(link, "\\") {
		common.ApiErrorMsg(c, "导出日志失败")
		return true
	}
	// Let the browser navigate directly without forwarding API headers to storage.
	common.ApiSuccess(c, gin.H{"archive_url": link})
	return true
}

func validLogExportRange(start, end int64) bool {
	if start <= 0 || end < start || end > 253402300799 { // last second of year 9999 UTC
		return false
	}
	from := time.Unix(start, 0).In(logExportZone)
	// Clamp to the last day of the next month instead of rolling into March.
	lastDay := time.Date(from.Year(), from.Month()+2, 0, 0, 0, 0, 0, logExportZone).Day()
	limit := time.Date(from.Year(), from.Month()+1, min(from.Day(), lastDay),
		from.Hour(), from.Minute(), from.Second(), 0, logExportZone)
	return end <= limit.Unix()
}

func ExportAllRequestLogs(c *gin.Context) {
	exportRequestLogs(c, logFilter(c, true))
}

func ExportUserRequestLogs(c *gin.Context) {
	exportRequestLogs(c, logFilter(c, false))
}

var requestLogTypes = map[int]string{
	model.LogTypeConsume: "消费",
	model.LogTypeError:   "错误",
	model.LogTypeRefund:  "退款",
}

func exportRequestLogs(c *gin.Context, filter model.LogFilter) {
	c.Header("Cache-Control", "private, no-store")
	if !validLogExportRange(filter.Start, filter.End) {
		common.ApiErrorMsg(c, "请选择有效的起止时间，单次导出最多 1 个月")
		return
	}
	if _, ok := requestLogTypes[filter.Type]; !ok && filter.Type != model.LogTypeUnknown {
		common.ApiErrorMsg(c, "仅可导出消费、错误和退款日志")
		return
	}

	if serveLogArchive(c, filter) {
		return
	}

	var writer *csv.Writer
	err := filter.WalkRequestLogs(c.Request.Context(), func(logs []*model.Log) error {
		if writer == nil {
			c.Header("Content-Type", "text/csv; charset=utf-8")
			c.Header("Content-Disposition", fmt.Sprintf("attachment; filename=request-logs-%d-%d.csv", filter.Start, filter.End))
			if _, err := c.Writer.WriteString("\uFEFF"); err != nil {
				return err
			}
			writer = csv.NewWriter(c.Writer)
			header := []string{"时间 (UTC+8)", "请求 ID", "任务 ID", "类型", "令牌名称", "模型", "分组", "耗时 (秒)", "流式", "输入 Tokens", "输出 Tokens", "额度 (原始值)", "计费来源", "IP", "详情"}
			if filter.Admin {
				header = append(header, "用户 ID", "用户名", "渠道 ID", "渠道名称")
			}
			if err := writer.Write(header); err != nil {
				return err
			}
		}
		for _, log := range logs {
			if err := writer.Write(requestLogCSVRow(log, filter.Admin)); err != nil {
				return err
			}
		}
		writer.Flush()
		return writer.Error()
	})
	if err != nil {
		if c.Request.Context().Err() != nil {
			return
		}
		common.SysError("request log export failed: " + err.Error())
		if !c.Writer.Written() {
			common.ApiErrorMsg(c, "导出日志失败")
		} else {
			// An incomplete download must not end with a valid CSV record.
			_, _ = c.Writer.WriteString("ERROR: incomplete export")
		}
		return
	}
	if writer == nil {
		c.Status(http.StatusNoContent)
	}
}

// Prefix formula-like text before encoding it for spreadsheet applications.
func csvText(value string) string {
	trimmed := strings.TrimLeftFunc(value, func(r rune) bool {
		return unicode.IsSpace(r) || unicode.IsControl(r) || r == '\uFEFF'
	})
	if trimmed != "" && strings.ContainsAny(trimmed[:1], "=+-@") {
		return "'" + value
	}
	return value
}

func requestLogCSVRow(log *model.Log, admin bool) []string {
	// Never include the raw Other payload, which can contain admin diagnostics.
	var other struct {
		TaskID        string `json:"task_id"`
		BillingSource string `json:"billing_source"`
	}
	if log.Other != "" {
		_ = common.UnmarshalJsonStr(log.Other, &other)
	}
	row := []string{
		time.Unix(log.CreatedAt, 0).In(logExportZone).Format(time.DateTime),
		csvText(log.RequestId), csvText(other.TaskID), requestLogTypes[log.Type],
		csvText(log.TokenName), csvText(log.ModelName), csvText(log.Group),
		strconv.Itoa(log.UseTime), strconv.FormatBool(log.IsStream),
		strconv.Itoa(log.PromptTokens), strconv.Itoa(log.CompletionTokens), strconv.Itoa(log.Quota),
		csvText(other.BillingSource), csvText(log.Ip), csvText(log.Content),
	}
	if admin {
		row = append(row, strconv.Itoa(log.UserId), csvText(log.Username), strconv.Itoa(log.ChannelId), csvText(log.ChannelName))
	}
	return row
}
