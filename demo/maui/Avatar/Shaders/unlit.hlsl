// 光を当てない材料。Paint は絵のあるもの、Fill は1色のもの（線と影）
// 直したら build.sh で変換しなおす（.spv は Android、.metal は iOS 用）

cbuffer PerDraw : register(b0)
{
    row_major float4x4 WorldViewProj;
};

cbuffer PerMaterial : register(b1)
{
    float4 Color;
};

Texture2D Paint : register(t0);
SamplerState PaintSampler : register(s0);

struct Painted
{
    float4 Position : SV_POSITION;
    float2 TexCoord : TEXCOORD0;
};

// 画面は sRGB への変換をしないので、ここで変換する
float4 ToScreen(float4 color)
{
    float3 srgb = lerp(1.055 * pow(max(color.rgb, 0), 1 / 2.4) - 0.055, color.rgb * 12.92, step(color.rgb, 0.0031308));
    return float4(srgb, color.a);
}

Painted PaintVS(float3 position : POSITION, float2 texCoord : TEXCOORD0)
{
    Painted output;
    output.Position = mul(float4(position, 1), WorldViewProj);
    output.TexCoord = texCoord;
    return output;
}

float4 PaintPS(Painted input) : SV_Target
{
    return ToScreen(Paint.Sample(PaintSampler, input.TexCoord) * Color);
}

float4 FillVS(float3 position : POSITION) : SV_POSITION
{
    return mul(float4(position, 1), WorldViewProj);
}

float4 FillPS() : SV_Target
{
    return ToScreen(Color);
}
