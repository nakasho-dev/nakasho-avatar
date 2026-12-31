import RealityKit
import SwiftUI

/// ねずみの 3D 表示。play が変わると動きを切りかえ、1回だけの動きが終わると onFinished を1度呼ぶ。
struct AvatarView: View {
    let play: MotionPlayer.Play
    let onFinished: (MotionPlayer.Play) -> Void

    @State private var stage = AvatarStage()
    @State private var failed = false
    // 指を離したときも、途中で取り消されたときも、自動で初めの値に戻る。
    @GestureState private var dragged = CGSize.zero
    @GestureState private var pinched: CGFloat = 1

    var body: some View {
        RealityView { content in
            do {
                try await stage.build(in: &content)
            } catch {
                failed = true
            }
        } placeholder: {
            Text("読みこみ中")
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .accessibilityElement()
        .accessibilityLabel("卒業帽のねずみ")
        .overlay {
            if failed { Text("ねずみを読みこめませんでした") }
        }
        .foregroundStyle(Color(red: 0x17 / 255, green: 0x11 / 255, blue: 0x0C / 255))
        .contentShape(Rectangle())
        .gesture(drag.simultaneously(with: pinch))
        .onTapGesture(count: 2) { stage.resetCamera() }
        .onGeometryChange(for: CGSize.self) { $0.size } action: { stage.resize(to: $0) }
        .onChange(of: play, initial: true) { stage.show(play, onFinished: onFinished) }
    }

    private var drag: some Gesture {
        DragGesture(minimumDistance: 4).updating($dragged) { value, last, _ in
            stage.turn(x: value.translation.width - last.width, y: value.translation.height - last.height)
            last = value.translation
        }
    }

    private var pinch: some Gesture {
        MagnifyGesture().updating($pinched) { value, last, _ in
            stage.zoom(by: value.magnification / last)
            last = value.magnification
        }
    }
}

/// 3D の中身(ねずみ、影、背景、カメラ)と、その動き。
@MainActor
private final class AvatarStage {
    private enum LoadError: Error { case noAnimation }

    private static let fade: TimeInterval = 0.28
    private static let paper = UIColor(red: 0xDF / 255, green: 0xB9 / 255, blue: 0x7F / 255, alpha: 1)
    private static let shadow = UIColor(red: 0x7D / 255, green: 0x4D / 255, blue: 0x22 / 255, alpha: 1)
    /// USDZ の Ink と OutlineInk の色。
    private static let line = UIColor(red: 0.052, green: 0.036, blue: 0.024, alpha: 1)

    private var camera = Entity()
    private var aspect: Float = 1
    private var yaw: Float = 30
    private var pitch: Float = 7
    private var zoom: Float = 1

    private var animated: [(entity: Entity, clips: [Motion: AnimationResource])] = []
    private var frames: EventSubscription?
    private var wanted: MotionPlayer.Play?
    private var shown: MotionPlayer.Play?
    private var remaining: TimeInterval?
    private var onFinished: (MotionPlayer.Play) -> Void = { _ in }

    // MARK: 組み立て

    func build(in content: inout RealityViewCameraContent) async throws {
        content.camera = .virtual
        content.renderingEffects.dynamicRange = .standard
        content.renderingEffects.motionBlur = .disabled
        content.renderingEffects.antialiasing = .multisample4X

        camera = Entity()
        camera.components.set(
            PerspectiveCameraComponent(
                near: 0.05, far: 50, fieldOfViewInDegrees: 22, fieldOfViewOrientation: .vertical))
        camera.addChild(Self.makeBackground())
        moveCamera()
        content.add(camera)

        let mouse = try await Entity(named: "graduate-mouse-all")
        let owners = Self.animationOwners(in: mouse)
        guard !owners.isEmpty else { throw LoadError.noAnimation }
        animated = try owners.map { ($0, try Self.clips(of: $0)) }
        Self.flatten(mouse)

        content.add(mouse)
        content.add(Self.makeShadow())

        shown = nil
        frames = content.subscribe(to: SceneEvents.Update.self) { [weak self] event in
            self?.advance(by: event.deltaTime)
        }
    }

    /// 動きは根元のエンティティが持つとは限らないので、根元から順に探す。
    private static func animationOwners(in entity: Entity) -> [Entity] {
        entity.availableAnimations.isEmpty ? entity.children.flatMap(animationOwners) : [entity]
    }

    /// 1本の時間に並んだ動きを、1つずつ切り出す。
    private static func clips(of entity: Entity) throws -> [Motion: AnimationResource] {
        guard let whole = entity.availableAnimations.max(by: { $0.definition.duration < $1.definition.duration })
        else { throw LoadError.noAnimation }
        var clips: [Motion: AnimationResource] = [:]
        for motion in Motion.allCases {
            // ファイルでは動きのあとも最後の姿勢が続く。少し長く切り、次の動きを待つ間に姿勢が戻るのを防ぐ。
            // 最後の「立ちあがる」のあとは何もない。ファイルの終わりを越えると、始めの姿勢に戻ってしまう。
            let tail = motion.loops ? 0 : 0.1
            let end = min(motion.startTime + motion.duration + tail, whole.definition.duration)
            let view = AnimationView(
                source: whole.definition, name: motion.rawValue, fillMode: .forwards,
                trimStart: motion.startTime, trimEnd: end)
            let clip = try AnimationResource.generate(with: view)
            clips[motion] = motion.loops ? clip.repeat() : clip
        }
        return clips
    }

    /// 絵の色のまま見せるため、光も色の補正も受けない材質に替える。
    private static func flatten(_ entity: Entity) {
        if var model = entity.components[ModelComponent.self] {
            model.materials = model.materials.map { material in
                guard let loaded = material as? PhysicallyBasedMaterial else { return material }
                var flat = UnlitMaterial(applyPostProcessToneMap: false)
                if let picture = loaded.emissiveColor.texture {
                    flat.color = .init(texture: picture)
                } else {
                    flat.color = .init(tint: line)
                }
                // 輪郭線は裏返した形なので、裏面を描くと全体が黒くなる。
                flat.faceCulling = .back
                return flat
            }
            entity.components.set(model)
        }
        entity.children.forEach(flatten)
    }

    /// RealityView には背景色の設定がないので、カメラの奥に紙色の板を置く。
    private static func makeBackground() -> Entity {
        var paint = UnlitMaterial(applyPostProcessToneMap: false)
        paint.color = .init(tint: paper)
        let wall = Entity()
        wall.components.set(ModelComponent(mesh: .generatePlane(width: 40, height: 40), materials: [paint]))
        wall.position = [0, 0, -10]
        return wall
    }

    private static func makeShadow() -> Entity {
        var paint = UnlitMaterial(applyPostProcessToneMap: false)
        paint.color = .init(tint: shadow)
        // RealityKit は光の量(リニア)で重ねるので、ほかのデモと同じ 45% のままだと薄く見える。
        paint.blending = .transparent(opacity: 0.58)
        let floor = Entity()
        // 角を丸めきった正方形(半径1の円)を、だ円に縮める。
        floor.components.set(
            ModelComponent(mesh: .generatePlane(width: 2, depth: 2, cornerRadius: 1), materials: [paint]))
        floor.scale = [0.1175, 1, 0.085]
        floor.position = [0, -0.0026, 0.012]
        return floor
    }

    // MARK: 動き

    func show(_ play: MotionPlayer.Play, onFinished: @escaping (MotionPlayer.Play) -> Void) {
        wanted = play
        self.onFinished = onFinished
    }

    /// 毎フレーム呼ばれる。場面に入る前の playAnimation は効かないので、再生はここで始める。
    private func advance(by time: TimeInterval) {
        guard let wanted, animated.allSatisfy({ $0.entity.isActive }) else { return }
        if wanted != shown {
            for (entity, clips) in animated {
                guard let clip = clips[wanted.motion] else { continue }
                // 今見えている姿勢から溶けこませる。切りかえの途中でも飛ばない。
                entity.playAnimation(
                    clip, transitionDuration: shown == nil ? 0 : Self.fade, handoffType: .snapshotAndReplace())
            }
            shown = wanted
            remaining = wanted.motion.loops ? nil : wanted.motion.duration
        } else if let left = remaining {
            remaining = left > time ? left - time : nil
            if remaining == nil { onFinished(wanted) }
        }
    }

    // MARK: カメラ

    func resize(to size: CGSize) {
        guard size.width > 0, size.height > 0 else { return }
        aspect = Float(size.width / size.height)
        moveCamera()
    }

    /// 指の動きにねずみがついてくる向きに回す。
    func turn(x: CGFloat, y: CGFloat) {
        yaw = (yaw - Float(x) * 0.5).truncatingRemainder(dividingBy: 360)
        pitch = min(max(pitch + Float(y) * 0.5, -5), 45)
        moveCamera()
    }

    func zoom(by factor: CGFloat) {
        zoom = min(max(zoom * Float(factor), 0.6), 2.5)
        moveCamera()
    }

    func resetCamera() {
        (yaw, pitch, zoom) = (30, 7, 1)
        moveCamera()
    }

    private func moveCamera() {
        let target: SIMD3<Float> = [0, 0.205, 0]
        // 縦長の画面では、横がはみ出さないように下がる。
        let distance = 1.21 * max(1, 0.6 / aspect) / zoom
        let (side, up) = (yaw * .pi / 180, pitch * .pi / 180)
        let direction: SIMD3<Float> = [sin(side) * cos(up), sin(up), cos(side) * cos(up)]
        camera.look(at: target, from: target + direction * distance, relativeTo: nil)
    }
}

/// graduate-mouse-all.usdz(1秒30コマ)での始まりと長さ。
private extension Motion {
    var startTime: TimeInterval {
        switch self {
        case .idle: 0
        case .walk: 5
        case .run: 7
        case .jump: 8
        case .wave: 10
        case .bow: 13
        case .talk: 16
        case .dance: 20
        case .hatToss: 25
        case .sitDown: 29
        case .sitIdle: 31
        case .standUp: 36
        }
    }

    var duration: TimeInterval {
        let frames: Double =
            switch self {
            case .idle, .dance, .sitIdle: 120
            case .walk: 28
            case .run: 16
            case .jump: 47
            case .wave: 74
            case .bow: 69
            case .talk: 96
            case .hatToss: 95
            case .sitDown, .standUp: 43
            }
        return frames / 30
    }
}
