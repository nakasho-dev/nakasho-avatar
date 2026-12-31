#include <metal_stdlib>
#include <simd/simd.h>

using namespace metal;

struct PerMaterial
{
    float4 Color;
};

struct PaintPS_out
{
    float4 _entryPointOutput [[color(0)]];
};

struct PaintPS_in
{
    float2 input_TexCoord [[user(locn0)]];
};

fragment PaintPS_out PaintPS(PaintPS_in in [[stage_in]], constant PerMaterial& _76 [[buffer(1)]], texture2d<float> Paint [[texture(20)]], sampler PaintSampler [[sampler(0)]])
{
    PaintPS_out out = {};
    float4 _115 = Paint.sample(PaintSampler, in.input_TexCoord) * _76.Color;
    out._entryPointOutput = float4(mix((pow(fast::max(_115.xyz, float3(0.0)), float3(0.4166666567325592041015625)) * 1.05499994754791259765625) - float3(0.054999999701976776123046875), _115.xyz * 12.9200000762939453125, step(_115.xyz, float3(0.003130800090730190277099609375))), _115.w);
    return out;
}

