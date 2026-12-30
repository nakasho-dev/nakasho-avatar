import Shared
import SwiftUI

/// Compose の画面にはめこむ 3D 表示。Kotlin からの「この動きを再生」を AvatarView に伝える。
final class RealityKitAvatar: NativeAvatar {
    private let host = UIHostingController(
        rootView: AvatarView(play: .init(motion: .idle, number: 0), onFinished: { _ in }))

    var viewController: UIViewController { host }

    init() {
        // 既定の白い背景が、読みこみ中に見えないようにする。
        host.view.backgroundColor = UIColor(named: "Paper")
    }

    func play(clip: String, number: Int32, onFinished: @escaping () -> Void) {
        guard let motion = Motion(rawValue: clip) else { return }
        // onFinished だけを持たせる。self を持たせると、互いに持ち合って解放されなくなる。
        host.rootView = AvatarView(play: .init(motion: motion, number: Int(number))) { _ in onFinished() }
    }
}
