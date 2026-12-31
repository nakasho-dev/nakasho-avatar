using Evergine.Common.Graphics;
using Evergine.Common.IO;
using Evergine.Components.Animation;
using Evergine.Components.Graphics3D;
using Evergine.Framework;
using Evergine.Framework.Graphics;
using Evergine.Framework.Graphics.Effects;
using Evergine.Framework.Runtimes;
using Evergine.Framework.Services;
using Evergine.Mathematics;
using Evergine.Runtimes.GLB;

namespace AvatarDemo;

public class AvatarScene : Scene
{
    private const float Fade = 0.28f; // 動きをつなぐ秒数
    private static readonly (float Azimuth, float Elevation, float Zoom) Home = (30, 7, 1);
    private static readonly Vector3 Target = new(0, 0.205f, 0);

    private readonly AssetsService assets;
    private readonly Model mouse;
    private readonly Model shadow;
    private readonly Camera3D camera = new()
    {
        FieldOfView = MathHelper.ToRadians(22),
        NearPlane = 0.05f,
        FarPlane = 20,
        HDREnabled = false,
        // 画面には sRGB の値をそのまま書くので、変換されない方に入れる
        LinearBackgroundColor = new LinearColor(0xDF / 255f, 0xB9 / 255f, 0x7F / 255f, 1),
    };
    private readonly Transform3D cameraPlace = new();

    private Animation3D animation = null!;
    private AnimationTrackClip? clip;
    private int number;
    private bool finished = true;
    private (float Azimuth, float Elevation, float Zoom) view = Home;

    private AvatarScene(AssetsService assets, Model mouse, Model shadow)
    {
        this.assets = assets;
        this.mouse = mouse;
        this.shadow = shadow;
    }

    public event Action<int>? Finished;

    public static async Task<AvatarScene> Load(GraphicsContext graphics, AssetsService assets, Func<string, Task<Stream>> openAsset)
    {
        var paint = await UnlitEffect.Load(graphics, openAsset, "Paint");
        var fill = await UnlitEffect.Load(graphics, openAsset, "Fill");
        var sampler = Sampler(graphics);
        var glb = new GLBRuntime(graphics, new AssetsDirectory(), assets);
        return new AvatarScene(assets, await Read("graduate-mouse.glb"), await Read("shadow.glb"));

        async Task<Model> Read(string name)
        {
            using var stream = await openAsset(name);
            using var bytes = new MemoryStream(); // 途中に戻れないストリームでも読めるように
            await stream.CopyToAsync(bytes);
            bytes.Position = 0;
            return await glb.Read(bytes, data => MakeMaterial(paint, fill, sampler, data));
        }
    }

    private static async Task<Material> MakeMaterial(Effect paint, Effect fill, SamplerState sampler, MaterialData data)
    {
        var (texture, _) = await data.GetBaseColorTextureAndSampler();
        var blends = data.AlphaMode == AlphaMode.Blend;

        var state = RenderStateDescription.Default;
        state.DepthStencilState.DepthWriteMask = !blends;
        state.BlendState.RenderTarget0.BlendEnable = blends;
        state.BlendState.RenderTarget0.SourceBlendColor = Blend.SourceAlpha;
        state.BlendState.RenderTarget0.DestinationBlendColor = Blend.InverseSourceAlpha;
        state.BlendState.RenderTarget0.SourceBlendAlpha = Blend.One;
        state.BlendState.RenderTarget0.DestinationBlendAlpha = Blend.InverseSourceAlpha;

        var material = new Material(texture is null ? fill : paint)
        {
            LayerDescription = new RenderLayerDescription { Order = blends ? 1 : 0, RenderState = state },
        };
        material.CBuffers[UnlitEffect.ColorBuffer].SetBufferData(Linear(data.BaseColor), 0);
        if (texture is not null)
        {
            material.SetTexture(texture, 0);
            material.SetSampler(sampler, 0);
        }
        return material;
    }

    // Evergine は材料の色を 1/2.2 乗して持っているので、元に戻す
    private static Vector4 Linear(Color color) =>
        new(MathF.Pow(color.R / 255f, 2.2f), MathF.Pow(color.G / 255f, 2.2f), MathF.Pow(color.B / 255f, 2.2f), color.A / 255f);

    private static SamplerState Sampler(GraphicsContext graphics)
    {
        var description = SamplerStateDescription.Default;
        description.Filter = TextureFilter.Anisotropic;
        description.MaxAnisotropy = 16;
        description.AddressU = description.AddressV = description.AddressW = TextureAddressMode.Clamp;
        return graphics.Factory.CreateSamplerState(ref description);
    }

    protected override void CreateScene()
    {
        Managers.EntityManager.Add(new Entity("Camera").AddComponent(cameraPlace).AddComponent(camera));

        var body = mouse.InstantiateModelHierarchy("Mouse", assets);
        foreach (var renderer in body.FindComponentsInChildren<SkinnedMeshRenderer>())
        {
            renderer.UseComputeSkinning = false;
        }
        animation = body.FindComponent<Animation3D>();
        animation.PlayAutomatically = false;
        Managers.EntityManager.Add(body);
        Managers.EntityManager.Add(shadow.InstantiateModelHierarchy("Shadow", assets));
    }

    public void Play(Motion motion, int number, bool loops)
    {
        // 前の動きは消えきるまで中に残るので、続けて切りかえても飛ばない
        var next = new AnimationTrackClip(mouse.Animations[motion.ToString()], loops, 1, null, null);
        animation.PlayAnimation(next, clip is null ? 0 : Fade);
        clip = next;
        this.number = number;
        finished = loops;
    }

    public void Rotate(float dx, float dy)
    {
        view.Azimuth -= dx * 0.5f;
        view.Elevation = Math.Clamp(view.Elevation + dy * 0.4f, -5, 45);
    }

    public void Zoom(float factor) => view.Zoom = Math.Clamp(view.Zoom * factor, 0.6f, 2.5f);

    public void ResetView() => view = Home;

    protected override void Update(TimeSpan gameTime)
    {
        // 幅の狭い画面では、横がはみ出さないように下がる
        var distance = 1.21f * Math.Max(1, 0.6f / camera.AspectRatio) / view.Zoom;
        var (azimuth, elevation) = (MathHelper.ToRadians(view.Azimuth), MathHelper.ToRadians(view.Elevation));
        cameraPlace.Position = Target + distance * new Vector3(
            MathF.Cos(elevation) * MathF.Sin(azimuth),
            MathF.Sin(elevation),
            MathF.Cos(elevation) * MathF.Cos(azimuth));
        cameraPlace.LookAt(Target);

        base.Update(gameTime);

        if (finished || clip is null || clip.PlayTime < clip.EndAnimationTime) return;
        finished = true;
        Finished?.Invoke(number);
    }
}
