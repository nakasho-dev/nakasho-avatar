package dev.nakasho.avatar.demo

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.IntSize
import dev.nakasho.avatar.demo.resources.Res
import io.github.erkko68.filament.ColorGrading
import io.github.erkko68.filament.Engine
import io.github.erkko68.filament.ToneMapper
import io.github.erkko68.filament.View
import io.github.erkko68.filament.compose.FilamentSceneView
import io.github.erkko68.filament.compose.OnFrame
import io.github.erkko68.filament.compose.rememberFilamentEngine
import io.github.erkko68.filament.compose.rememberFilamentViewState
import io.github.erkko68.filament.compose.scene.AntiAliasing
import io.github.erkko68.filament.compose.scene.CameraState
import io.github.erkko68.filament.compose.scene.Direction
import io.github.erkko68.filament.compose.scene.Dithering
import io.github.erkko68.filament.compose.scene.GltfInstance
import io.github.erkko68.filament.compose.scene.LinearColor
import io.github.erkko68.filament.compose.scene.Position
import io.github.erkko68.filament.compose.scene.PostProcessing
import io.github.erkko68.filament.compose.scene.Projection
import io.github.erkko68.filament.compose.scene.Skybox
import io.github.erkko68.filament.compose.scene.Viewpoint
import io.github.erkko68.filament.compose.scene.rememberCameraState
import io.github.erkko68.filament.compose.scene.rememberGltfAsset
import io.github.erkko68.filament.gltfio.Animator
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import io.github.erkko68.filament.Dithering as DitheringMode

/** 背景の紙の色。 */
val Paper = Color(0xFFDFB97F)

/** 輪郭は MSAA でなめらかにする。色の変換は [FlatColors] で決める。 */
private val FlatLook = PostProcessing(
    colorGrade = null,
    antiAliasing = AntiAliasing(msaaEnabled = true, fxaaEnabled = false),
    dithering = Dithering(DitheringMode.NONE),
)

/**
 * ねずみの 3D 表示。Android も iOS も、ここに書いたとおりに Filament が描く。
 * [play] が変わると動きを切りかえ、1 回だけの動きが終わると [onFinished] を 1 度呼ぶ。
 * 端末の回転で画面を作り直さない設定(Android の configChanges)なら、カメラの向きも残る。
 */
@Composable
fun AvatarView(
    play: MotionPlayer.Play,
    onFinished: (MotionPlayer.Play) -> Unit,
    modifier: Modifier = Modifier,
) {
    var failed by remember { mutableStateOf(false) }
    val engine = rememberFilamentEngine()
    val mouse = rememberGltfAsset(engine = engine, onError = { failed = true }) {
        Res.readBytes("files/graduate-mouse.glb")
    }
    val shadow = rememberGltfAsset(engine = engine, onError = { failed = true }) {
        Res.readBytes("files/shadow.glb")
    }

    val camera = rememberCameraState(
        initialProjection = Projection.Perspective(fovDegrees = 22.0, near = 0.05, far = 20.0),
    )
    val orbit = remember(camera) { Orbit(camera) }
    val viewState = rememberFilamentViewState()
    var size by remember { mutableStateOf(IntSize.Zero) }

    val mixer = remember { MotionMixer() }
    var animator by remember { mutableStateOf<Animator?>(null) }
    var drawn by remember { mutableStateOf(false) }
    OnFrame { frame ->
        animator?.let {
            mixer.advance(it, frame.deltaSeconds, play, onFinished)
            // GPU が遅れている間は、骨を動かしても絵は出ていない。
            // 画面の中央に何が描けたかをときどき聞き、ねずみだと答えが来たら、隠すのをやめる
            if (!drawn && mixer.frames % 10 == 1) {
                viewState.pick(size.width / 2, size.height / 2) { if (it.renderable != 0) drawn = true }
            }
        }
    }

    Box(
        modifier
            .semantics { contentDescription = "卒業帽のねずみ" }
            .onSizeChanged {
                size = it
                if (it.height > 0) orbit.resize(it.width.toFloat() / it.height)
            }
            .pointerInput(orbit) {
                detectTransformGestures { _, pan, zoom, _ ->
                    orbit.drag(pan.x.toDp().value, pan.y.toDp().value)
                    orbit.pinch(zoom)
                }
            }
            .pointerInput(orbit) { detectTapGestures(onDoubleTap = { orbit.reset() }) },
    ) {
        FilamentSceneView(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            cameraState = camera,
            viewState = viewState,
            postProcessing = FlatLook,
            // 骨で大きく動く(帽子投げ)と、元の外接箱を使うカリングで消えることがある
            frustumCullingEnabled = false,
            shadows = null,
        ) {
            Skybox(LinearColor.fromComposeColor(Paper))
            GltfInstance(mouse, onCreate = { animator = instance.animator })
            GltfInstance(
                shadow,
                onCreate = {
                    // Filament は光の量(リニア)で重ねるので、GLB の 45% のままだと薄く見える
                    instance.materialInstances.first().setParameter("baseColorFactor", 0.205f, 0.074f, 0.016f, 0.58f)
                },
            )
        }
        // 後片付けは書いた順の逆に進む。FilamentSceneView より後に置き、先に外す
        viewState.view?.let { FlatColors(engine, it) }
        // 最初の絵ができるまで 3D の場所は黒いので、紙の色で隠す
        if (!drawn) {
            Box(Modifier.fillMaxSize().background(Paper), contentAlignment = Alignment.Center) {
                Text(if (failed) "モデルを読みこめませんでした" else "読みこみ中")
            }
        }
    }
}

/**
 * 絵の色をそのまま出すため、トーンマッピングはしない。
 * filament-kmp の ColorGrade では表の細かさを変えられず、既定の 32 だと白が少し暗くなるので、自分で作る。
 */
@Composable
private fun FlatColors(engine: Engine, view: View) {
    DisposableEffect(engine, view) {
        val grading = ToneMapper.Linear().use {
            ColorGrading.Builder().toneMapper(it).dimensions(64).build(engine)
        }
        view.colorGrading = grading
        onDispose {
            view.colorGrading = null
            engine.destroy(grading)
        }
    }
}

/** 指の操作で決まるカメラの向き。角度は度。 */
private class Orbit(private val camera: CameraState) {
    private var azimuth = START_AZIMUTH
    private var elevation = START_ELEVATION
    private var zoom = 1f
    private var aspect = 1f

    fun resize(aspect: Float) {
        this.aspect = aspect
        moveCamera()
    }

    fun drag(dx: Float, dy: Float) {
        azimuth -= dx * DEGREES_PER_DP
        elevation = (elevation + dy * DEGREES_PER_DP).coerceIn(-5f, 45f)
        moveCamera()
    }

    fun pinch(factor: Float) {
        zoom = (zoom * factor).coerceIn(0.6f, 2.5f)
        moveCamera()
    }

    fun reset() {
        azimuth = START_AZIMUTH
        elevation = START_ELEVATION
        zoom = 1f
        moveCamera()
    }

    private fun moveCamera() {
        // 細長い画面では、横が切れないように下がる
        val distance = 1.21f * max(1f, 0.6f / aspect) / zoom
        val side = azimuth * PI.toFloat() / 180
        val up = elevation * PI.toFloat() / 180
        val target = Position(0f, 0.205f, 0f)
        val eye = target + Direction(cos(up) * sin(side), sin(up), cos(up) * cos(side)) * distance
        camera.viewpoint = Viewpoint(eye, target)
    }

    private companion object {
        const val START_AZIMUTH = 30f
        const val START_ELEVATION = 7f
        const val DEGREES_PER_DP = 0.4f
    }
}

/**
 * どの瞬間に切り替えても飛ばないように、重みを少しずつ移して動きを混ぜる。
 * filament-kmp の AnimationState は 2 つまでしか混ぜず、1 回だけの動きが終わると先頭の姿勢に戻るので、使わない。
 */
private class MotionMixer {
    /** 再生中の動き。切り替え中は複数が重なる。 */
    private class Clip(val play: MotionPlayer.Play, val index: Int, val duration: Float) {
        var time = 0f
        var weight = 0f
        var finished = false
    }

    private val clips = mutableListOf<Clip>() // 先頭が最新

    /** 骨を動かした回数。 */
    var frames = 0
        private set

    fun advance(
        animator: Animator,
        seconds: Float,
        play: MotionPlayer.Play,
        onFinished: (MotionPlayer.Play) -> Unit,
    ) {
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
        frames++

        if (!play.motion.loops && !newest.finished && newest.time >= newest.duration) {
            newest.finished = true
            onFinished(play)
        }
    }

    private companion object {
        const val FADE_SECONDS = 0.28f
    }
}
