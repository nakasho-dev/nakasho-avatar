using Evergine.Common.Graphics;
using Evergine.Framework.Assets.AssetParts;
using Evergine.Framework.Graphics.Effects;
using Evergine.Framework.Graphics.Effects.Analyzer;
using Evergine.Framework.Graphics.Effects.Models;
using Evergine.Mathematics;

namespace AvatarDemo;

// Evergine の標準エフェクトは NuGet に入っていないので、変換しておいた Shaders/unlit.hlsl を直接わたす
public static class UnlitEffect
{
    public const int ColorBuffer = 1;

    private const string Pass = "Default";

    // name は Paint（絵のあるもの）か Fill（1色のもの）
    public static async Task<Effect> Load(GraphicsContext graphics, Func<string, Task<Stream>> openAsset, string name)
    {
        var extension = graphics.BackendType switch
        {
            GraphicsBackend.Vulkan => "spv",
            GraphicsBackend.Metal => "metal",
            var other => throw new NotSupportedException($"{other}"),
        };

        List<GraphicsResourceInfo> resources =
        [
            new ConstantBufferInfo("PerDraw", 0, 0, 64, UpdatePolicy.PerDrawCall,
                [new("WorldViewProj", typeof(Matrix4x4).FullName!, 0, "WorldViewProjection")]),
            new ConstantBufferInfo("PerMaterial", ColorBuffer, 0, 16, UpdatePolicy.None,
                [new("Color", typeof(Vector4).FullName!, 0, "")]),
        ];
        List<GraphicsResourceUsage> usages =
        [
            new ConstantBufferUsage(0, ShaderStages.Vertex, [new(0, true)]),
            new ConstantBufferUsage(ColorBuffer, ShaderStages.Pixel, [new(0, true)]),
        ];
        var input = new LayoutDescription().Add(new ElementDescription(ElementFormat.Float3, ElementSemanticType.Position));
        if (name == "Paint")
        {
            resources.Add(new TextureInfo("Paint", 0, 0, TextureType.Texture2D, TextureInfo.TextureSemantic.None, 0));
            resources.Add(new SamplerInfo("PaintSampler", 0, 0));
            usages.Add(new GraphicsResourceUsage(0, GraphicsResourceInfo.ResourceTypes.Texture, ShaderStages.Pixel));
            usages.Add(new GraphicsResourceUsage(0, GraphicsResourceInfo.ResourceTypes.Sampler, ShaderStages.Pixel));
            input.Add(new ElementDescription(ElementFormat.Float2, ElementSemanticType.TexCoord));
        }

        var combination = new PrecompiledCombination(Pass, [], new InputLayouts().Add(input), [.. usages]);
        combination.SetStageFilename(ShaderStages.Vertex, 0);
        combination.SetStageFilename(ShaderStages.Pixel, 1);

        return new EffectFromFile(graphics, new EffectAssets
        {
            DirectivesGroups = [],
            ResourceLayoutInfo = [.. resources],
            Files = [await Read($"{name}VS.{extension}"), await Read($"{name}PS.{extension}")],
            PrecompiledPasses =
            [
                new PrecompiledPass
                {
                    PassName = Pass,
                    EntryPoints = new EntryPoints { VertexShader = $"{name}VS", PixelShader = $"{name}PS" },
                    UsedDirectives = [],
                    CompilerParameters = CompilerParameters.Default,
                    OverridedRenderLayerProperties = [],
                    Combinations = [combination],
                },
            ],
        });

        async Task<FileInfoPart> Read(string file)
        {
            using var stream = await openAsset(file);
            using var bytes = new MemoryStream();
            await stream.CopyToAsync(bytes);
            return new FileInfoPart(file, bytes.ToArray());
        }
    }
}
