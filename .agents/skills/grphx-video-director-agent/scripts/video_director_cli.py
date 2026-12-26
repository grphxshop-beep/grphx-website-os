#!/usr/bin/env python3
"""
GRPHX Video Director — Unified GPU Render Dispatcher (ComfyUI + Modal Serverless)
Supports:
  - Automatic prompt sanitization (routes negative leakage safely to negative node)
  - Auto-detection of Blackwell-safe SageAttention 2 (`PatchSageAttentionKJ` -> `sageattn_qk_int8_pv_fp16_cuda`)
  - Optional optical-flow RIFE frame interpolation (`--rife-mult 2` for silky 16fps -> 32fps!)
  - Surgical rerolls (`--only 2,4`)
  - Dual backends: direct ComfyUI (`--backend comfy`) or zero-idle Modal Serverless (`--backend modal`)
"""
import argparse
import base64
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prompt_sanitizer import sanitize_prompt


def upload_image_comfy(base_url: str, img_path: Path) -> str:
    boundary = "----GRPHXDirectorBoundary9K3M2P"
    img_bytes = img_path.read_bytes()
    mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{img_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + img_bytes + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
        f"--{boundary}--\r\n"
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))["name"]


def detect_comfy_capabilities(base_url: str) -> dict:
    """Check whether KJNodes SageAttention 2 and RIFE VFI nodes are installed on the GPU."""
    caps = {"sage_kj": False, "rife_vfi": False}
    try:
        info = json.loads(urllib.request.urlopen(f"{base_url}/object_info/PatchSageAttentionKJ", timeout=10).read().decode())
        caps["sage_kj"] = "PatchSageAttentionKJ" in info
    except Exception:
        pass
    try:
        info = json.loads(urllib.request.urlopen(f"{base_url}/object_info/RIFE%20VFI", timeout=10).read().decode())
        caps["rife_vfi"] = "RIFE VFI" in info
    except Exception:
        pass
    return caps


def build_wan22_workflow(
    image_name: str,
    clip_id: str,
    positive: str,
    negative: str,
    seed: int,
    width: int,
    height: int,
    length: int,
    use_sage_kj: bool = False,
    rife_mult: int = 1,
    end_image_name: str | None = None,
) -> dict:
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "strength_model": 1.0}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "strength_model": 1.0}},
        "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": 5.0}},
        "6": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["4", 0], "shift": 5.0}},
        "7": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan"}},
        "8": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": positive}},
        "10": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": negative}},
        "11": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "13": {
            "class_type": "WanFirstLastFrameToVideo" if end_image_name else "WanImageToVideo",
            "inputs": {
                "positive": ["9", 0],
                "negative": ["10", 0],
                "vae": ["8", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
                "start_image": ["11", 0],
            },
        },
    }
    if end_image_name:
        wf["12"] = {"class_type": "LoadImage", "inputs": {"image": end_image_name}}
        wf["13"]["inputs"]["end_image"] = ["12", 0]

    high_model_ref = ["5", 0]
    low_model_ref = ["6", 0]
    if use_sage_kj:
        # Blackwell RTX 5090 (sm_120) safe CUDA attention kernel
        wf["50"] = {"class_type": "PatchSageAttentionKJ", "inputs": {"model": ["5", 0], "sage_attention": "sageattn_qk_int8_pv_fp16_cuda"}}
        wf["51"] = {"class_type": "PatchSageAttentionKJ", "inputs": {"model": ["6", 0], "sage_attention": "sageattn_qk_int8_pv_fp16_cuda"}}
        high_model_ref = ["50", 0]
        low_model_ref = ["51", 0]

    wf["14"] = {
        "class_type": "KSamplerAdvanced",
        "inputs": {
            "model": high_model_ref,
            "add_noise": "enable",
            "noise_seed": seed,
            "steps": 4,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "positive": ["13", 0],
            "negative": ["13", 1],
            "latent_image": ["13", 2],
            "start_at_step": 0,
            "end_at_step": 2,
            "return_with_leftover_noise": "enable",
        },
    }
    wf["15"] = {
        "class_type": "KSamplerAdvanced",
        "inputs": {
            "model": low_model_ref,
            "add_noise": "disable",
            "noise_seed": seed,
            "steps": 4,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "positive": ["13", 0],
            "negative": ["13", 1],
            "latent_image": ["14", 0],
            "start_at_step": 2,
            "end_at_step": 10000,
            "return_with_leftover_noise": "disable",
        },
    }
    wf["16"] = {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["8", 0]}}

    video_images_ref = ["16", 0]
    out_fps = 16.0
    if rife_mult > 1:
        wf["60"] = {
            "class_type": "RIFE VFI",
            "inputs": {
                "ckpt_name": "rife47.pth",
                "frames": ["16", 0],
                "clear_cache_after_n_frames": 10,
                "multiplier": rife_mult,
                "fast_mode": True,
                "ensemble": True,
                "scale_factor": 1.0,
            },
        }
        video_images_ref = ["60", 0]
        out_fps = 16.0 * rife_mult

    wf["17"] = {"class_type": "CreateVideo", "inputs": {"images": video_images_ref, "fps": out_fps}}
    wf["18"] = {
        "class_type": "SaveVideo",
        "inputs": {"video": ["17", 0], "filename_prefix": f"director/{clip_id}", "format": "mp4", "codec": "h264"},
    }
    return wf


def run_on_comfy(base_url: str, img_path: Path, wf: dict, out_mp4: Path):
    uploaded = upload_image_comfy(base_url, img_path)
    wf["11"]["inputs"]["image"] = uploaded
    req = urllib.request.Request(
        f"{base_url}/prompt",
        data=json.dumps({"prompt": wf}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    pid = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["prompt_id"]
    print(f"  Queued -> prompt_id={pid}", flush=True)
    t0 = time.time()
    while True:
        hist = json.loads(urllib.request.urlopen(f"{base_url}/history/{pid}", timeout=20).read().decode("utf-8"))
        if pid in hist:
            status = hist[pid].get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI error: {json.dumps(status)[:500]}")
            for node_out in (hist[pid].get("outputs") or {}).values():
                for k in ("videos", "images", "gifs"):
                    for item in node_out.get(k) or []:
                        if item.get("filename", "").endswith(".mp4"):
                            q = urllib.parse.urlencode(
                                {"filename": item["filename"], "subfolder": item.get("subfolder", ""), "type": item.get("type", "output")}
                            )
                            data = urllib.request.urlopen(f"{base_url}/view?{q}", timeout=120).read()
                            out_mp4.write_bytes(data)
                            print(f"  DONE in {time.time() - t0:.1f}s -> {out_mp4.name} ({len(data)/1e6:.2f} MB)", flush=True)
                            return
            raise RuntimeError(f"No .mp4 found in ComfyUI outputs for {pid}")
        time.sleep(3)


def run_on_modal(modal_url: str, img_path: Path, wf: dict, out_mp4: Path, retries: int = 3, end_img_path: Path | None = None):
    wf["11"]["inputs"]["image"] = img_path.name
    inputs_map = {img_path.name: base64.b64encode(img_path.read_bytes()).decode("ascii")}
    if end_img_path is not None:
        wf["12"]["inputs"]["image"] = end_img_path.name
        inputs_map[end_img_path.name] = base64.b64encode(end_img_path.read_bytes()).decode("ascii")
    payload = {
        "workflow": wf,
        "inputs": inputs_map,
    }
    body = json.dumps(payload).encode("utf-8")
    last_err = None
    for attempt in range(1, retries + 1):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                modal_url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=260) as resp:
                raw_bytes = resp.read()
            res = json.loads(raw_bytes.decode("utf-8"))
            if res.get("status") != "ok" or not res.get("mp4_b64"):
                raise RuntimeError(f"Modal render failed: {res}")
            data = base64.b64decode(res["mp4_b64"])
            out_mp4.write_bytes(data)
            print(f"  MODAL DONE in {time.time() - t0:.1f}s -> {out_mp4.name} ({len(data)/1e6:.2f} MB)", flush=True)
            return
        except Exception as e:
            last_err = e
            print(f"  [WARN] attempt {attempt}/{retries} failed after {time.time() - t0:.1f}s: {e}", flush=True)
            if attempt < retries:
                time.sleep(5)
    raise RuntimeError(f"Modal render failed after {retries} attempts: {last_err}")


def main():
    ap = argparse.ArgumentParser(description="Dispatch sanitized Wan 2.2 shots to ComfyUI or Modal Serverless")
    ap.add_argument("--shots", required=True, help="JSON file of shots")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--backend", choices=["comfy", "modal"], default="comfy")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:18188")
    ap.add_argument(
        "--modal-url",
        default="https://grphx-shop--grphx-wan22-serverless-grphxwanworker-render.us-east.modal.run",
    )
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--length", type=int, default=81)
    ap.add_argument("--rife-mult", type=int, default=1, help="Set 2 for optical-flow 16fps -> 32fps")
    ap.add_argument("--only", default="", help="Optional comma-separated 1-based shot numbers")
    ap.add_argument("--skip-existing", action="store_true", help="Skip clips that already exist (>100KB)")
    ap.add_argument("--dry-run", action="store_true", help="Print sanitized workflows without calling GPU")
    args = ap.parse_args()

    shots_path = Path(args.shots)
    raw = json.loads(shots_path.read_text(encoding="utf-8"))
    shots = raw["shots"] if isinstance(raw, dict) and "shots" in raw else raw
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    only_set = set(int(x) for x in args.only.split(",") if x.strip()) if args.only else set(range(1, len(shots) + 1))

    caps = {"sage_kj": False, "rife_vfi": False}
    if not args.dry_run and args.backend == "comfy":
        caps = detect_comfy_capabilities(args.comfy_url.rstrip("/"))
        print(f"ComfyUI capabilities: {caps}", flush=True)
    elif args.backend == "modal":
        caps = {"sage_kj": True, "rife_vfi": args.rife_mult > 1}

    for idx, s in enumerate(shots, start=1):
        if idx not in only_set:
            continue
        san = sanitize_prompt(s["prompt"], s.get("negative_prompt", ""))
        img_path = Path(s["image"])
        if not img_path.is_absolute():
            img_path = shots_path.parent / img_path
        end_img_path = None
        if s.get("end_image"):
            end_img_path = Path(s["end_image"])
            if not end_img_path.is_absolute():
                end_img_path = shots_path.parent / end_img_path
        use_rife = args.rife_mult if (args.rife_mult > 1 and caps["rife_vfi"]) else 1
        wf = build_wan22_workflow(
            image_name=img_path.name,
            clip_id=s["id"],
            positive=san["positive_clean"],
            negative=san["negative_merged"],
            seed=int(s.get("seed", 404000 + idx)),
            width=int(s.get("width", args.width)),
            height=int(s.get("height", args.height)),
            length=int(s.get("length", args.length)),
            use_sage_kj=caps["sage_kj"],
            rife_mult=use_rife,
            end_image_name=end_img_path.name if end_img_path else None,
        )
        mode_tag = "FLF2V" if end_img_path else "I2V"
        print(f"\n[{idx}/{len(shots)}] {s['id']} | mode={mode_tag} | moved_to_neg={san['moved_to_negative']} | sage2={caps['sage_kj']} | rife={use_rife}x", flush=True)
        if args.dry_run:
            continue
        out_mp4 = out_dir / f"{s['id']}.mp4"
        if args.skip_existing and out_mp4.exists() and out_mp4.stat().st_size > 100_000:
            print(f"  SKIP (already exists: {out_mp4.stat().st_size/1e6:.2f} MB)", flush=True)
            continue
        if args.backend == "comfy":
            run_on_comfy(args.comfy_url.rstrip("/"), img_path, wf, out_mp4)
        else:
            if not args.modal_url:
                raise SystemExit("--modal-url required for --backend modal")
            run_on_modal(args.modal_url, img_path, wf, out_mp4, end_img_path=end_img_path)


if __name__ == "__main__":
    main()
