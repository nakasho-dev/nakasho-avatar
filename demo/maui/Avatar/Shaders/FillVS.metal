#include <metal_stdlib>
#include <simd/simd.h>

using namespace metal;

struct PerDraw
{
    float4x4 WorldViewProj;
};

struct FillVS_out
{
    float4 gl_Position [[position]];
};

struct FillVS_in
{
    float3 position [[attribute(0)]];
};

vertex FillVS_out FillVS(FillVS_in in [[stage_in]], constant PerDraw& _17 [[buffer(0)]])
{
    FillVS_out out = {};
    out.gl_Position = _17.WorldViewProj * float4(in.position, 1.0);
    return out;
}

