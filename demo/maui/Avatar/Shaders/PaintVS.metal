#include <metal_stdlib>
#include <simd/simd.h>

using namespace metal;

struct PerDraw
{
    float4x4 WorldViewProj;
};

struct PaintVS_out
{
    float2 _entryPointOutput_TexCoord [[user(locn0)]];
    float4 gl_Position [[position]];
};

struct PaintVS_in
{
    float3 position [[attribute(0)]];
    float2 texCoord [[attribute(1)]];
};

vertex PaintVS_out PaintVS(PaintVS_in in [[stage_in]], constant PerDraw& _25 [[buffer(0)]])
{
    PaintVS_out out = {};
    out.gl_Position = _25.WorldViewProj * float4(in.position, 1.0);
    out._entryPointOutput_TexCoord = in.texCoord;
    return out;
}

