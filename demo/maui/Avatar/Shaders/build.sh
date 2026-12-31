#!/bin/sh
# unlit.hlsl を変換する。glslang と spirv-cross が要る（apt install glslang-tools spirv-cross / brew install glslang spirv-cross）
# 番号のずらし方は Evergine の決まりに合わせている（Vulkan は sampler +40・texture +60、Metal は texture +20）
set -eu
cd "$(dirname "$0")"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

compile() { # 入口 ステージ テクスチャ サンプラー 出力
    glslangValidator -D -V --quiet -e "$1" -S "$2" --stb "$2" "$3" --ssb "$2" "$4" -o "$5" unlit.hlsl
}

for entry in PaintVS PaintPS FillVS FillPS; do
    case $entry in *VS) stage=vert ;; *) stage=frag ;; esac
    compile $entry $stage 60 40 $entry.spv
    compile $entry $stage 20 0 "$work/$entry.spv"
    spirv-cross --msl --msl-ios --msl-version 20000 --msl-decoration-binding "$work/$entry.spv" --output $entry.metal
done
