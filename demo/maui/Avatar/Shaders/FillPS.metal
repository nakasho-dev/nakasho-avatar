#include <metal_stdlib>
#include <simd/simd.h>

using namespace metal;

struct PerMaterial
{
    float4 Color;
};

struct FillPS_out
{
    float4 _entryPointOutput [[color(0)]];
};

fragment FillPS_out FillPS(constant PerMaterial& _56 [[buffer(1)]])
{
    FillPS_out out = {};
    out._entryPointOutput = float4(mix((pow(fast::max(_56.Color.xyz, float3(0.0)), float3(0.4166666567325592041015625)) * 1.05499994754791259765625) - float3(0.054999999701976776123046875), _56.Color.xyz * 12.9200000762939453125, step(_56.Color.xyz, float3(0.003130800090730190277099609375))), _56.Color.w);
    return out;
}

