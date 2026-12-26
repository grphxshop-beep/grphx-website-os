#!/usr/bin/env python3
"""
GRPHX Creative OS v3.0 — Modal Serverless Pay-Per-Second GPU Worker
- Zero idle GPU cost (scales to ₹0/hr automatically after 90s idle!)
- Caches all 36GB Wan 2.2 + LightX2V weights on persistent Modal Volume (`grphx-wan22-models`)
- Includes:
    * ComfyUI-KJNodes (`PatchSageAttentionKJ` -> `sageattn_qk_int8_pv_fp16_cuda`, Blackwell & L40S safe!)
    * ComfyUI-Frame-Interpolation (RIFE 4.7 optical-flow 16fps -> 32fps)
    * ComfyUI-WanVideoWrapper + ComfyUI-VideoHelperSuite
    * ComfyUI_DiffuEraser (zero-reroll object removal) + ComfyUI_MatAnyone_Kytra (subject matting)
- Exposes HTTPS POST `/render` compatible with `video_director_cli.py --backend modal`

One-time deploy from Mac:
  pip install modal
  modal setup
  modal run modal_wan22_worker.py::bootstrap_weights
  modal deploy modal_wan22_worker.py
"""

import base64
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

try:
    import modal
except ImportError:
    modal = None

APP_NAME = "grphx-wan22-serverless"

if modal is not None:
    models_vol = modal.Volume.from_name("grphx-wan22-models", create_if_missing=True)

    image = (
        modal.Image.debian_slim(python_version="3.12")
        .apt_install("git", "ffmpeg", "aria2", "curl", "libgl1", "libglib2.0-0")
        .pip_install(
            "torch>=2.8.0",
            "torchvision",
            "torchaudio",
            "triton",
            "sageattention",
            "einops",
            "ftfy",
            "accelerate",
            "safetensors",
            "pillow",
            "fastapi",
            "uvicorn",
        )
        .run_commands(
            "git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git /comfy",
            "pip install --no-cache-dir -r /comfy/requirements.txt",
            "git clone --depth 1 https://github.com/kijai/ComfyUI-KJNodes.git /comfy/custom_nodes/ComfyUI-KJNodes",
            "git clone --depth 1 https://github.com/kijai/ComfyUI-WanVideoWrapper.git /comfy/custom_nodes/ComfyUI-WanVideoWrapper",
            "git clone --depth 1 https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git /comfy/custom_nodes/ComfyUI-VideoHelperSuite",
            "git clone --depth 1 https://github.com/Fannovel16/ComfyUI-Frame-Interpolation.git /comfy/custom_nodes/ComfyUI-Frame-Interpolation",
            "git clone --depth 1 https://github.com/smthemex/ComfyUI_DiffuEraser.git /comfy/custom_nodes/ComfyUI_DiffuEraser",
            "git clone --depth 1 https://github.com/KytraScript/ComfyUI_MatAnyone_Kytra.git /comfy/custom_nodes/ComfyUI_MatAnyone_Kytra",
            "pip install --no-cache-dir -r /comfy/custom_nodes/ComfyUI-KJNodes/requirements.txt || true",
            "pip install --no-cache-dir -r /comfy/custom_nodes/ComfyUI-WanVideoWrapper/requirements.txt || true",
            "pip install --no-cache-dir -r /comfy/custom_nodes/ComfyUI-VideoHelperSuite/requirements.txt || true",
            "pip install --no-cache-dir -r /comfy/custom_nodes/ComfyUI-Frame-Interpolation/requirements-no-cupy.txt || true",
        )
    )

    app = modal.App(APP_NAME, image=image)

    @app.function(
        cpu=8.0,
        volumes={"/models": models_vol},
        timeout=2400,
        scaledown_window=60,
    )
    def bootstrap_weights(with_control: bool = False, with_animate: bool = False):
        """Run once (`modal run modal_wan22_worker.py::bootstrap_weights`) to cache weights on the persistent volume."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        base = "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files"
        files = [
            (f"{base}/vae/wan_2.1_vae.safetensors", "/models/vae/wan_2.1_vae.safetensors"),
            (f"{base}/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "/models/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"),
            (f"{base}/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "/models/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"),
            (f"{base}/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "/models/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
            (f"{base}/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "/models/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"),
            (f"{base}/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "/models/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"),
        ]
        if with_control:
            files.extend([
                (f"{base}/diffusion_models/wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors", "/models/diffusion_models/wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors"),
                (f"{base}/diffusion_models/wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors", "/models/diffusion_models/wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors"),
            ])
        if with_animate:
            files.append((
                "https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main/Wan22Animate/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors",
                "/models/diffusion_models/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors",
            ))

        def fetch_one(item):
            url, dest = item
            Path(dest).parent.mkdir(parents=True, exist_ok=True)
            aria_ctrl = Path(f"{dest}.aria2")
            if Path(dest).exists() and not aria_ctrl.exists() and Path(dest).stat().st_size > 10_000_000:
                print(f"[SKIP] {Path(dest).name}", flush=True)
                return dest
            print(f"[START] {Path(dest).name}", flush=True)
            subprocess.check_call([
                "aria2c", "-c", "-x", "16", "-s", "16", "-k", "4M",
                "--summary-interval=30", "--console-log-level=warn",
                "-d", str(Path(dest).parent), "-o", Path(dest).name, url,
            ])
            print(f"[DONE] {Path(dest).name} ({Path(dest).stat().st_size / 1e9:.2f} GB)", flush=True)
            return dest

        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(fetch_one, item) for item in files]
            for f in as_completed(futs):
                f.result()
                models_vol.commit()
        return {"status": "cached", "files": len(files)}

    @app.cls(
        gpu="L40S",
        volumes={"/models": models_vol},
        timeout=600,
        scaledown_window=90,
    )
    class GRPHXWanWorker:
        @modal.enter()
        def start_comfy(self):
            for sub in ("text_encoders", "vae", "diffusion_models", "loras", "clip_vision"):
                src = Path("/models") / sub
                dst = Path("/comfy/models") / sub
                if src.exists():
                    if dst.exists() and not dst.is_symlink():
                        subprocess.run(["rm", "-rf", str(dst)], check=False)
                    if not dst.exists():
                        os.symlink(str(src), str(dst))
            self.comfy_log = open("/tmp/comfy.log", "w+")
            self.proc = subprocess.Popen(
                ["python3", "/comfy/main.py", "--listen", "127.0.0.1", "--port", "8188"],
                stdout=self.comfy_log,
                stderr=subprocess.STDOUT,
            )
            ready = False
            for _ in range(150):
                if self.proc.poll() is not None:
                    self.comfy_log.flush()
                    self.comfy_log.seek(0)
                    print("[COMFY CRASHED]:\n" + self.comfy_log.read()[-3000:], flush=True)
                    break
                try:
                    urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=2)
                    ready = True
                    print("[COMFY READY on 127.0.0.1:8188]", flush=True)
                    break
                except Exception:
                    time.sleep(1)
            if not ready:
                self.comfy_log.flush()
                self.comfy_log.seek(0)
                print("[COMFY NOT READY LOG]:\n" + self.comfy_log.read()[-3000:], flush=True)

        @modal.fastapi_endpoint(method="POST")
        def render(self, payload: dict):
            """
            Accepts:
              {"workflow": {...comfy_api_prompt...}, "inputs": {"start_frame.jpg": "<base64>"}}
            Returns:
              {"status": "ok", "filename": "...", "mp4_b64": "..."}
            """
            # Ensure ComfyUI is ready and check optional nodes
            try:
                urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=5)
            except Exception as e:
                tail = Path("/tmp/comfy.log").read_text()[-2500:] if Path("/tmp/comfy.log").exists() else ""
                return {"status": "comfy_not_ready", "error": str(e), "log_tail": tail}

            in_dir = Path("/comfy/input")
            in_dir.mkdir(parents=True, exist_ok=True)
            for fname, b64 in (payload.get("inputs") or {}).items():
                (in_dir / Path(fname).name).write_bytes(base64.b64decode(b64))

            wf = dict(payload["workflow"])
            wf.pop("_meta", None)

            # Graceful fallback if PatchSageAttentionKJ isn't loaded
            try:
                obj = json.loads(urllib.request.urlopen("http://127.0.0.1:8188/object_info/PatchSageAttentionKJ", timeout=5).read().decode())
                has_sage_kj = "PatchSageAttentionKJ" in obj
            except Exception:
                has_sage_kj = False
            if not has_sage_kj:
                for nid in list(wf.keys()):
                    if wf[nid].get("class_type") == "PatchSageAttentionKJ":
                        upstream = wf[nid]["inputs"]["model"]
                        del wf[nid]
                        for other in wf.values():
                            for k, v in list((other.get("inputs") or {}).items()):
                                if v == [nid, 0]:
                                    other["inputs"][k] = upstream

            req = urllib.request.Request(
                "http://127.0.0.1:8188/prompt",
                data=json.dumps({"prompt": wf}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                queued = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
            except urllib.error.HTTPError as e:
                return {"status": "comfy_prompt_rejected", "code": e.code, "body": e.read().decode("utf-8", errors="ignore")[:1500]}
            pid = queued["prompt_id"]

            for _ in range(240):
                hist = json.loads(urllib.request.urlopen(f"http://127.0.0.1:8188/history/{pid}", timeout=10).read().decode())
                if pid in hist:
                    status = hist[pid].get("status", {})
                    if status.get("status_str") == "error":
                        return {"status": "error", "details": status}
                    outputs = hist[pid].get("outputs") or {}
                    for node_out in outputs.values():
                        for key in ("videos", "images", "gifs"):
                            for item in node_out.get(key) or []:
                                if item.get("filename", "").endswith(".mp4"):
                                    fp = Path("/comfy/output") / item.get("subfolder", "") / item["filename"]
                                    if fp.exists():
                                        return {
                                            "status": "ok",
                                            "filename": item["filename"],
                                            "mp4_b64": base64.b64encode(fp.read_bytes()).decode("ascii"),
                                        }
                    return {"status": "done_no_video", "outputs": outputs}
                time.sleep(2)
            return {"status": "timeout", "prompt_id": pid}
