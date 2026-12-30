import Shared
import SwiftUI

@main
struct AvatarDemoApp: App {
    var body: some Scene {
        WindowGroup {
            ComposeView()
                .ignoresSafeArea()
                .background(Color("Paper"))
        }
    }
}

private struct ComposeView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        MainViewControllerKt.MainViewController(makeAvatar: { RealityKitAvatar() })
    }

    func updateUIViewController(_ controller: UIViewController, context: Context) {}
}
