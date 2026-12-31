import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kotlin.multiplatform.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
}

kotlin {
    android {
        namespace = "dev.nakasho.avatar.demo.shared"
        // Compose Multiplatform 1.13 は 37.1 以上でないとビルドできない
        compileSdk { version = release(37) { minorApiLevel = 2 } }
        minSdk = 31
        compilerOptions { jvmTarget = JvmTarget.JVM_11 }
        androidResources { enable = true } // モデルを assets に入れるため
        withHostTest {}
    }

    listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
        target.binaries.framework {
            baseName = "Shared"
            isStatic = true
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.material3)
            implementation(libs.compose.resources)
            implementation(libs.compose.ui)
            implementation(libs.filament.compose)
            implementation(libs.filament.gltfio)
        }
        commonTest.dependencies {
            implementation(libs.kotlin.test)
        }
    }
}

/** モデルはこのフォルダに複製せず、ビルドのときにリポジトリから取りこむ。 */
abstract class CopyModels : DefaultTask() {
    @get:InputFiles
    abstract val models: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @get:Inject
    abstract val files: FileSystemOperations

    @TaskAction
    fun copy() {
        files.sync {
            from(models)
            into(outputDir.dir("files")) // Res.readBytes で読めるのは files の中だけ
        }
    }
}

val copyModels = tasks.register<CopyModels>("copyModels") {
    models.from("../../../models/graduate-mouse.glb", "../../common/shadow.glb")
    outputDir = layout.buildDirectory.dir("models")
}

compose.resources {
    packageOfResClass = "dev.nakasho.avatar.demo.resources"
    customDirectory("commonMain", copyModels.flatMap { it.outputDir })
}
