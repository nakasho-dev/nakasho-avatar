package dev.nakasho.avatar.demo

import android.util.Log
import android.view.SurfaceView
import android.view.View
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.colorspace.ColorSpaces
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.google.android.filament.ColorGrading
import com.google.android.filament.EntityManager
import com.google.android.filament.Skybox
import com.google.android.filament.ToneMapper
import com.google.android.filament.gltfio.AssetLoader
import com.google.android.filament.gltfio.ResourceLoader
import com.google.android.filament.gltfio.UbershaderProvider
import com.google.android.filament.utils.ModelViewer
import com.google.android.filament.utils.Utils
import java.lang.ref.Reference
import java.nio.ByteBuffer
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.tan
import com.google.android.filament.View as FilamentView

actual val rendererName = "Filament"

/** 指の操作で決まるカメラの向き。角度は度。 */
class Orbit {
    var azimuth = START_AZIMUTH
        private set
    var elevation = START_ELEVATION
        private set
    var zoom = 1f
        private set

    fun drag(dx: Float, dy: Float) {
        azimuth -= dx * DEGREES_PER_DP
        elevation = (elevation + dy * DEGREES_PER_DP).coerceIn(-5f, 45f)
    }

    fun pinch(factor: Float) {
        zoom = (zoom * factor).coerceIn(0.6f, 2.5f)
    }

    fun reset() {
        azimuth = START_AZIMUTH
        elevation = START_ELEVATION
        zoom = 1f
    }

    private companion object {
        const val START_AZIMUTH = 30f
        const val START_ELEVATION = 7f
        const val DEGREES_PER_DP = 0.4f
    }
}

private enum class LoadState { Loading, Ready, Failed }

/** 端末の回転で画面を作り直さない設定(configChanges)なら、カメラの向きも残る。 */
@Composable
actual fun AvatarView(
    play: MotionPlayer.Play,
    onFinished: (MotionPlayer.Play) -> Unit,
    modifier: Modifier,
) {
    val currentPlay by rememberUpdatedState(play)
    val currentOnFinished by rememberUpdatedState(onFinished)
    val orbit = remember { Orbit() }
    var state by remember { mutableStateOf(LoadState.Loading) }
    var renderer by remember { mutableStateOf<AvatarRenderer?>(null) }
    val lifecycle = LocalLifecycleOwner.current.lifecycle

    // 画面が前面にある間だけ描く
    LaunchedEffect(renderer, lifecycle) {
        val avatar = renderer ?: return@LaunchedEffect
        lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            avatar.resetClock()
            while (true) {
                withFrameNanos { if (avatar.draw(it, currentPlay, orbit, currentOnFinished)) state = LoadState.Ready }
            }
        }
    }

    Box(
        modifier
            .pointerInput(orbit) {
                detectTransformGestures { _, pan, zoom, _ ->
                    orbit.drag(pan.x.toDp().value, pan.y.toDp().value)
                    orbit.pinch(zoom)
                }
            }
            .pointerInput(orbit) { detectTapGestures(onDoubleTap = { orbit.reset() }) },
    ) {
        AndroidView(
            factory = { context ->
                SurfaceView(context).also { view ->
                    renderer = runCatching { AvatarRenderer(view) }
                        .onFailure {
                            Log.e("AvatarView", "読みこみに失敗", it)
                            state = LoadState.Failed
                        }
                        .getOrNull()
                }
            },
            modifier = Modifier.fillMaxSize(),
        )
        // 最初の絵ができるまで SurfaceView は黒いので、紙の色で隠す
        if (state != LoadState.Ready) {
            Box(Modifier.fillMaxSize().background(Paper), contentAlignment = Alignment.Center) {
                Text(if (state == LoadState.Loading) "読みこみ中" else "モデルを読みこめませんでした")
            }
        }
    }
}

/** 再生中のクリップ。切り替え中は複数が重なる。 */
private class Clip(val play: MotionPlayer.Play, val index: Int, val duration: Float) {
    var time = 0f
    var weight = 0f
    var finished = false
}

/** Filament でモデルと影を描く。[surfaceView] が画面から外れたら自分で後片付けする。 */
private class AvatarRenderer(private val surfaceView: SurfaceView) {
    private var alive = false

    init {
        // ModelViewer も同じ通知で Engine を破棄する。先に登録して、先に片付ける
        surfaceView.addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) = Unit
            override fun onViewDetachedFromWindow(v: View) = destroy()
        })
        Utils.init()
    }

    // manipulator = null にすると、カメラはこちらで動かせる
    private val viewer = ModelViewer(surfaceView, manipulator = null)
    private val engine = viewer.engine

    // 絵の色をそのまま出すため、トーンマッピングはしない
    private val colorGrading = run {
        val toneMapper = ToneMapper.Linear()
        val builder = ColorGrading.Builder()
            .toneMapper(toneMapper)
            .dimensions(64) // 既定の 32 だと白が少し暗くなる
        // build の途中で GC に回収されると落ちる。終わるまで手放さない(proguard-rules.pro も必要)
        builder.build(engine).also {
            Reference.reachabilityFence(toneMapper)
            Reference.reachabilityFence(builder)
        }
    }
    private val skybox = run {
        val color = Paper.convert(ColorSpaces.LinearSrgb)
        val builder = Skybox.Builder().color(color.red, color.green, color.blue, 1f)
        builder.build(engine).also { Reference.reachabilityFence(builder) }
    }

    // ModelViewer が持てるモデルは 1 つなので、影は別に読みこむ
    private val materials = UbershaderProvider(engine)
    private val shadowLoader = AssetLoader(engine, materials, EntityManager.get())
    private val shadow = requireNotNull(shadowLoader.createAsset(read("shadow.glb")))

    private val clips = mutableListOf<Clip>() // 先頭が最新
    private var lastFrameNanos = 0L
    private var drawnFrames = 0

    init {
        viewer.autoPlayAnimations = false
        viewer.scene.skybox = skybox
        viewer.view.colorGrading = colorGrading
        viewer.view.dithering = FilamentView.Dithering.NONE
        viewer.view.antiAliasing = FilamentView.AntiAliasing.NONE
        viewer.view.multiSampleAntiAliasingOptions =
            FilamentView.MultiSampleAntiAliasingOptions().apply { enabled = true }
        viewer.view.isShadowingEnabled = false
        // 縦の画角が 22 度になる焦点距離
        viewer.cameraFocalLength = (12 / tan(Math.toRadians(11.0))).toFloat()
        viewer.cameraNear = 0.05f
        viewer.cameraFar = 20f

        viewer.loadModelGlb(read("graduate-mouse.glb"))
        val model = requireNotNull(viewer.asset)
        // 骨で大きく動く(帽子投げ)と、元の外接箱を使うカリングで消えることがある
        val renderables = engine.renderableManager
        model.renderableEntities.forEach { renderables.setCulling(renderables.getInstance(it), false) }

        ResourceLoader(engine).apply {
            loadResources(shadow)
            destroy()
        }
        // Filament は光の量(リニア)で重ねるので、GLB の 45% のままだと薄く見える
        shadow.instance.materialInstances.first()
            .setParameter("baseColorFactor", 0.205f, 0.074f, 0.016f, 0.58f)
        shadow.releaseSourceData()
        viewer.scene.addEntities(shadow.entities)
        alive = true
    }

    /** 止まっていた時間を動きに数えない。 */
    fun resetClock() {
        lastFrameNanos = 0L
    }

    /** 1 コマ描く。読みこみが終わった絵が画面に出たら true。 */
    fun draw(
        frameNanos: Long,
        play: MotionPlayer.Play,
        orbit: Orbit,
        onFinished: (MotionPlayer.Play) -> Unit,
    ): Boolean {
        if (!alive) return false
        val seconds = if (lastFrameNanos == 0L) 0f else (frameNanos - lastFrameNanos) / 1e9f
        lastFrameNanos = frameNanos
        val loaded = viewer.progress >= 1f
        animate(if (loaded) seconds else 0f, play, onFinished)
        moveCamera(orbit)
        // render は命令を積むだけ。GPU が遅れている間は false になるので、
        // 何コマか描けたら最初の絵は画面に出ている(1 コマ目で隠すのをやめると黒く見える)
        if (viewer.render(frameNanos) && loaded) drawnFrames++
        return drawnFrames >= 3
    }

    /** どの瞬間に切り替えても飛ばないように、重みを少しずつ移して混ぜる。 */
    private fun animate(seconds: Float, play: MotionPlayer.Play, onFinished: (MotionPlayer.Play) -> Unit) {
        val animator = viewer.animator ?: return
        if (clips.firstOrNull()?.play != play) {
            val index = (0 until animator.animationCount)
                .first { animator.getAnimationName(it) == play.motion.name }
            val clip = Clip(play, index, animator.getAnimationDuration(index))
            if (clips.isEmpty()) clip.weight = 1f
            clips.add(0, clip)
        }
        val newest = clips.first()
        clips.forEach {
            it.time += seconds
            val step = seconds / FADE_SECONDS
            it.weight = (it.weight + if (it === newest) step else -step).coerceIn(0f, 1f)
        }
        clips.removeAll { it !== newest && it.weight == 0f }

        var sum = 0f
        clips.forEach {
            sum += it.weight
            // ちょうど終端の時刻は先頭に戻されるので、少し手前で止める
            val time = if (it.play.motion.loops) it.time % it.duration else min(it.time, it.duration - 0.001f)
            if (it === newest) {
                animator.applyAnimation(it.index, time)
            } else {
                animator.applyCrossFade(it.index, time, (sum - it.weight) / sum)
            }
        }
        animator.updateBoneMatrices()

        if (!play.motion.loops && !newest.finished && newest.time >= newest.duration) {
            newest.finished = true
            onFinished(play)
        }
    }

    private fun moveCamera(orbit: Orbit) {
        if (surfaceView.height == 0) return
        val aspect = surfaceView.width.toDouble() / surfaceView.height
        // 細長い画面では、横が切れないように下がる
        val distance = 1.21 * max(1.0, 0.6 / aspect) / orbit.zoom
        val azimuth = Math.toRadians(orbit.azimuth.toDouble())
        val elevation = Math.toRadians(orbit.elevation.toDouble())
        viewer.camera.lookAt(
            distance * cos(elevation) * sin(azimuth),
            TARGET_HEIGHT + distance * sin(elevation),
            distance * cos(elevation) * cos(azimuth),
            0.0, TARGET_HEIGHT, 0.0,
            0.0, 1.0, 0.0,
        )
    }

    private fun read(name: String): ByteBuffer =
        ByteBuffer.wrap(surfaceView.context.assets.open(name).use { it.readBytes() })

    private fun destroy() {
        if (!alive) return
        alive = false
        viewer.scene.skybox = null
        viewer.view.colorGrading = null
        viewer.scene.removeEntities(shadow.entities)
        shadowLoader.destroyAsset(shadow)
        shadowLoader.destroy()
        materials.destroyMaterials()
        materials.destroy()
        engine.destroySkybox(skybox)
        engine.destroyColorGrading(colorGrading)
    }

    private companion object {
        const val FADE_SECONDS = 0.28f
        const val TARGET_HEIGHT = 0.205
    }
}
