"""Final per-request 3D tariffs, separate from time-based video products."""
MODELS = {
    "sd3d-3.0": ("ByteDance", 6.5, "Seed3D 3.0 根据单张参考图生成带纹理的 GLB 模型，适合从产品图或角色原画创建三维资产。仅支持图生 3D。"),
    "tripo-p2": ("Tripo", 5.3, "Tripo P2 支持文字或单张图片生成带纹理的 GLB 模型，可用文字描述主体、材质和造型，也可直接提供参考图。"),
    "tripo-v3.1": ("Tripo", 1.8, "Tripo v3.1 支持文字或单张图片生成 GLB 模型，适合角色、道具和场景物件的三维草稿。"),
    "hyper-rodin-2.5": ("Hyper3D", 3.3, "Hyper3D Rodin 2.5 支持文字或单张图片生成带纹理的 GLB 模型，可用于概念设计与三维预览。"),

}


def endpoints(model, prefix=""):
    paths = {}
    if model != "sd3d-3.0":
        paths["tripo-text"] = {"path": prefix + "/v3/generation/text-to-model", "method": "POST"}
    paths["tripo-image"] = {"path": prefix + "/v3/generation/image-to-model", "method": "POST"}
    paths["tripo-query"] = {"path": prefix + "/v3/tasks/{task_id}", "method": "GET"}
    return paths
