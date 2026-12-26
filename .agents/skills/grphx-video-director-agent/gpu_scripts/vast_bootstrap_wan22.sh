#!/usr/bin/env bash
# GRPHX Creative OS v3.0 — 1-Click Blackwell RTX 5090 / L40S / 4090 GPU Bootstrap
# Upgrades over v2.5:
#   - Parallel aria2c -x 16 -s 16 downloads (~85s total for all 36GB Wan 2.2 weights!)
#   - Blackwell sm_120 (RTX 5090) safe SageAttention 2 via KJNodes (`sageattn_qk_int8_pv_fp16_cuda`)
#   - Optical-flow Frame Interpolation (`ComfyUI-Frame-Interpolation` -> RIFE 4.7 / GIMM-VFI 16fps -> 32fps)
#   - Optional Cinema Super-Resolution (`--with-upscale`: SeedVR2 + FlashVSR)
#   - Optional Zero-Reroll VFX (`--with-vfx`: DiffuEraser + MatAnyone 2 subject matting)
#   - `--fast` flag: minimal <2 min bootstrap (Wan 2.2 + LightX2V + KJNodes + RIFE only)
#
# Usage:
#   bash vast_bootstrap_wan22.sh --fast
#   bash vast_bootstrap_wan22.sh --with-rife --with-upscale --with-vfx
#   bash vast_bootstrap_wan22.sh --all
set -euo pipefail

FAST_MODE=0
WITH_RIFE=1
WITH_UPSCALE=0
WITH_VFX=0
WITH_ANIMATE=0
WITH_VACE=0
WITH_CONTROL=0
WITH_AUDIO=0
WITH_SAM2=0

for arg in "$@"; do
  case "$arg" in
    --fast)         FAST_MODE=1; WITH_RIFE=1 ;;
    --no-rife)      WITH_RIFE=0 ;;
    --with-rife)    WITH_RIFE=1 ;;
    --with-upscale) WITH_UPSCALE=1 ;;
    --with-vfx)     WITH_VFX=1; WITH_SAM2=1 ;;
    --with-animate) WITH_ANIMATE=1 ;;
    --with-vace)    WITH_VACE=1 ;;
    --with-control) WITH_CONTROL=1 ;;
    --with-audio)   WITH_AUDIO=1 ;;
    --with-sam2)    WITH_SAM2=1 ;;
    --all)
      WITH_RIFE=1; WITH_UPSCALE=1; WITH_VFX=1
      WITH_ANIMATE=1; WITH_VACE=1; WITH_CONTROL=1; WITH_AUDIO=1; WITH_SAM2=1
      ;;
  esac
done

COMFY_DIR="${COMFYUI_DIR:-}"
if [ -z "$COMFY_DIR" ]; then
  for candidate in /workspace/ComfyUI /opt/ComfyUI /root/ComfyUI /ComfyUI; do
    if [ -d "$candidate/models" ]; then
      COMFY_DIR="$candidate"
      break
    fi
  done
fi

if [ -z "$COMFY_DIR" ] || [ ! -d "$COMFY_DIR/models" ]; then
  echo "ERROR: Could not find ComfyUI directory. Export COMFYUI_DIR=/path/to/ComfyUI and re-run."
  exit 1
fi

echo "=== GRPHX Creative OS v3.0 GPU Bootstrap ==="
echo "ComfyUI: $COMFY_DIR | Fast=$FAST_MODE | RIFE=$WITH_RIFE | Upscale=$WITH_UPSCALE | VFX=$WITH_VFX"
nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader || true

# Ensure fast parallel downloader is available
command -v aria2c >/dev/null 2>&1 || (apt-get update -qq && apt-get install -y -qq aria2)

# 1. Install SageAttention 2 + core deps (do NOT force global --use-sage-attention on sm_120 Blackwell!)
echo "=== [1/4] Installing SageAttention 2 & video acceleration deps ==="
pip install --upgrade --no-cache-dir triton sageattention einops ftfy accelerate || \
  echo "[WARN] SageAttention wheel skipped — workflow will gracefully fall back to SDPA."

# 2. Install custom nodes
echo "=== [2/4] Installing ComfyUI custom nodes ==="
NODES_DIR="$COMFY_DIR/custom_nodes"
mkdir -p "$NODES_DIR"

clone_or_pull() {
  local repo="$1"
  local name="$2"
  local dest="$NODES_DIR/$name"
  if [ -d "$dest/.git" ]; then
    echo "[UPDATE] $name"
    git -C "$dest" pull --ff-only || true
  else
    echo "[CLONE] $name"
    git clone --depth 1 "$repo" "$dest"
  fi
  if [ -f "$dest/requirements.txt" ]; then
    pip install --no-cache-dir -r "$dest/requirements.txt" || true
  fi
}

# Core speed & video nodes
clone_or_pull "https://github.com/kijai/ComfyUI-KJNodes.git" "ComfyUI-KJNodes"
clone_or_pull "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git" "ComfyUI-VideoHelperSuite"

if [ "$WITH_RIFE" -eq 1 ]; then
  clone_or_pull "https://github.com/Fannovel16/ComfyUI-Frame-Interpolation.git" "ComfyUI-Frame-Interpolation"
fi

if [ "$FAST_MODE" -eq 0 ]; then
  clone_or_pull "https://github.com/kijai/ComfyUI-WanVideoWrapper.git" "ComfyUI-WanVideoWrapper"
  clone_or_pull "https://github.com/Fannovel16/comfyui_controlnet_aux.git" "comfyui_controlnet_aux"
  clone_or_pull "https://github.com/kijai/ComfyUI-segment-anything-2.git" "ComfyUI-segment-anything-2"
  clone_or_pull "https://github.com/kijai/ComfyUI-MMAudio.git" "ComfyUI-MMAudio"
fi

if [ "$WITH_UPSCALE" -eq 1 ]; then
  echo "=== Installing SeedVR2 & FlashVSR Video Super-Resolution ==="
  clone_or_pull "https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler.git" "ComfyUI-SeedVR2_VideoUpscaler"
  clone_or_pull "https://github.com/1038lab/ComfyUI-FlashVSR.git" "ComfyUI-FlashVSR"
fi

if [ "$WITH_VFX" -eq 1 ]; then
  echo "=== Installing DiffuEraser (Object Removal) & MatAnyone 2 (Subject Matting) ==="
  clone_or_pull "https://github.com/kijai/ComfyUI-segment-anything-2.git" "ComfyUI-segment-anything-2"
  clone_or_pull "https://github.com/smthemex/ComfyUI_DiffuEraser.git" "ComfyUI_DiffuEraser"
  clone_or_pull "https://github.com/KytraScript/ComfyUI_MatAnyone_Kytra.git" "ComfyUI_MatAnyone_Kytra"
fi

# 3. Parallel download of Wan 2.2 14B FP8 + LightX2V 4-Step LoRAs (~85s on datacenter fiber)
echo "=== [3/4] Downloading Wan 2.2 14B FP8 + LightX2V 4-Step LoRAs (parallel 16x) ==="
M="$COMFY_DIR/models"
mkdir -p "$M/text_encoders" "$M/vae" "$M/diffusion_models" "$M/loras" "$M/clip_vision"

BASE_URL="https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files"
KIJAI_URL="https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main"

dl_bg() {
  local url="$1"
  local dest="$2"
  if [ -f "$dest" ] && [ -s "$dest" ]; then
    echo "[SKIP] $(basename "$dest")"
    return 0
  fi
  aria2c -c -x 16 -s 16 -k 4M --summary-interval=0 -d "$(dirname "$dest")" -o "$(basename "$dest")" "$url" &
}

dl_bg "$BASE_URL/vae/wan_2.1_vae.safetensors" "$M/vae/wan_2.1_vae.safetensors"
dl_bg "$BASE_URL/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors" "$M/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"
dl_bg "$BASE_URL/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors" "$M/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"
dl_bg "$BASE_URL/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" "$M/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"
wait

dl_bg "$BASE_URL/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors" "$M/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"
dl_bg "$BASE_URL/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors" "$M/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"
wait

# Optional specialized models
if [ "$WITH_CONTROL" -eq 1 ]; then
  dl_bg "$BASE_URL/diffusion_models/wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors" "$M/diffusion_models/wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors"
  dl_bg "$BASE_URL/diffusion_models/wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors" "$M/diffusion_models/wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors"
  wait
fi

if [ "$WITH_ANIMATE" -eq 1 ]; then
  dl_bg "$KIJAI_URL/Wan22Animate/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors" "$M/diffusion_models/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors"
  dl_bg "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors" "$M/clip_vision/clip_vision_h.safetensors"
  wait
fi

if [ "$WITH_VACE" -eq 1 ]; then
  dl_bg "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/diffusion_models/wan2.1_vace_14B_fp8_e4m3fn.safetensors" "$M/diffusion_models/wan2.1_vace_14B_fp8_e4m3fn.safetensors"
  wait
fi

if [ "$WITH_SAM2" -eq 1 ]; then
  mkdir -p "$M/sam2"
  dl_bg "https://huggingface.co/Kijai/sam2-safetensors/resolve/main/sam2.1_hiera_large-fp16.safetensors" "$M/sam2/sam2.1_hiera_large-fp16.safetensors"
  wait
fi

if [ "$WITH_AUDIO" -eq 1 ]; then
  mkdir -p "$M/mmaudio"
  dl_bg "https://huggingface.co/Kijai/MMAudio_safetensors/resolve/main/mmaudio_large_44k_v2_fp16.safetensors" "$M/mmaudio/mmaudio_large_44k_v2_fp16.safetensors"
  dl_bg "https://huggingface.co/Kijai/MMAudio_safetensors/resolve/main/mmaudio_synchformer_fp16.safetensors" "$M/mmaudio/mmaudio_synchformer_fp16.safetensors"
  dl_bg "https://huggingface.co/Kijai/MMAudio_safetensors/resolve/main/mmaudio_vae_44k_fp16.safetensors" "$M/mmaudio/mmaudio_vae_44k_fp16.safetensors"
  wait
fi

echo "=== [4/4] Verification ==="
ls -lh "$M/diffusion_models/" "$M/loras/" "$M/text_encoders/" "$M/vae/"
echo "=== DONE! Restart ComfyUI cleanly (do NOT pass global --use-sage-attention on RTX 5090; PatchSageAttentionKJ handles CUDA SageAttn2 per-node!). ==="
