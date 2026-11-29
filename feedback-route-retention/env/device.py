"""Print model-runtime capabilities before sizing a training job."""
import importlib.metadata
import json
import platform
import sys

def version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None

info = {"python": sys.version.split()[0], "platform": platform.platform(),
        "torch": version("torch"), "transformers": version("transformers")}
if info["torch"]:
    import torch
    info["cuda_available"] = torch.cuda.is_available()
    if info["cuda_available"]:
        info["gpu"] = torch.cuda.get_device_name()
        info["gpu_free_bytes"], info["gpu_total_bytes"] = torch.cuda.mem_get_info()
print(json.dumps(info, indent=2))
