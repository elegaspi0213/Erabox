#!/usr/bin/env bash
# Builds the small ffmpeg.exe that Erabox bundles to play iPhone (HEVC) videos.
# Cross-compiles for 64-bit Windows on Ubuntu:  sudo apt-get install mingw-w64 nasm
#   tools/build_ffmpeg.sh OUT_DIR
# Only what Erabox needs is built: read .mov/.mp4, decode HEVC/H.264 (on the graphics card through
# D3D11VA/DXVA2 when it can, else in software), and encode H.264 with Windows' own Media Foundation
# encoder plus AAC audio. No GPL parts, so the result is LGPL 2.1 (see ffmpeg-LICENSE.txt).
set -euo pipefail
FFMPEG_TAG="${FFMPEG_TAG:-n7.1.1}"
OUT="$(realpath -m "${1:-ffmpeg-out}")"
WORK="$(mktemp -d)"
mkdir -p "$OUT"
git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$FFMPEG_TAG" https://github.com/FFmpeg/FFmpeg "$WORK/src"
cd "$WORK/src"
./configure \
  --target-os=mingw32 --arch=x86_64 --cross-prefix=x86_64-w64-mingw32- \
  --pkg-config=false --enable-static --disable-shared \
  --extra-ldflags=-static --extra-cflags=-Os \
  --disable-everything --disable-autodetect --disable-debug --disable-doc \
  --disable-ffplay --disable-ffprobe --disable-network --disable-iconv \
  --enable-w32threads --enable-mediafoundation --enable-d3d11va --enable-dxva2 \
  --enable-decoder=hevc,h264,mpeg4,aac,alac,mp3,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_f32le \
  --enable-encoder=h264_mf,aac,ppm \
  --enable-hwaccel=hevc_d3d11va,hevc_d3d11va2,h264_d3d11va,h264_d3d11va2,hevc_dxva2,h264_dxva2 \
  --enable-parser=hevc,h264,aac,mpeg4video \
  --enable-demuxer=mov,avi,matroska \
  --enable-muxer=mp4,image2pipe \
  --enable-protocol=file,pipe \
  --enable-filter=scale,format,colorspace,setparams,transpose,hflip,vflip,null,anull,aresample,aformat,pan \
  >"$WORK/configure.log" || { tail -40 "$WORK/configure.log"; exit 1; }
make -j"$(nproc)" >"$WORK/make.log" 2>&1 || { tail -40 "$WORK/make.log"; exit 1; }
x86_64-w64-mingw32-strip ffmpeg.exe
cp ffmpeg.exe "$OUT/ffmpeg.exe"
{
  echo "Erabox bundles ffmpeg ($FFMPEG_TAG), https://ffmpeg.org, licensed under the GNU LGPL 2.1 or later."
  echo "Source code: https://github.com/FFmpeg/FFmpeg/tree/$FFMPEG_TAG"
  echo "Built with tools/build_ffmpeg.sh in the Erabox repository, using this configuration:"
  sed -n 's/^#define FFMPEG_CONFIGURATION "\(.*\)"$/  \1/p' config.h
  echo
  cat COPYING.LGPLv2.1
} >"$OUT/ffmpeg-LICENSE.txt"
rm -rf "$WORK"
ls -l "$OUT"
