package controller

import (
	"github.com/QuantumNous/new-api/constant"
	"github.com/QuantumNous/new-api/model"
	"github.com/gin-gonic/gin"
	"net/http"
	"strconv"
	"strings"
)

func FetchTripo(c *gin.Context) {
	task, ok, err := model.GetByTaskId(c.GetInt("id"), c.Param("task_id"))
	if err != nil {
		c.JSON(500, gin.H{"code": 500, "message": "Task query failed"})
		return
	}
	if !ok || task == nil || task.Platform != constant.TaskPlatformTripo {
		c.JSON(404, gin.H{"code": 404, "message": "Task not found"})
		return
	}
	progress, _ := strconv.Atoi(strings.TrimSuffix(task.Progress, "%"))
	data := gin.H{"task_id": task.TaskID, "progress": progress, "status": "queued"}
	switch task.Status {
	case model.TaskStatusInProgress:
		data["status"] = "running"
	case model.TaskStatusSuccess:
		data["status"] = "success"
		data["progress"] = 100
		data["output"] = gin.H{"model_url": task.GetResultURL()}
	case model.TaskStatusFailure:
		data["status"] = "failed"
		data["error_message"] = task.FailReason
	}
	c.JSON(http.StatusOK, gin.H{"code": 0, "data": data})
}
