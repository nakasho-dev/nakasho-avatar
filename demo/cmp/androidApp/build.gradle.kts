plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
}

android {
    namespace = "dev.nakasho.avatar.demo"
    compileSdk { version = release(37) { minorApiLevel = 2 } }

    defaultConfig {
        applicationId = "dev.nakasho.avatar.cmp"
        minSdk = 31
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"
        // 実機(arm)とエミュレータ(x86_64)だけ。32 bit の x86 は入れない
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64") }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    buildFeatures { compose = true }

    // GLB は中の PNG がほとんどで、圧縮してもあまり縮まない
    androidResources { noCompress += "glb" }
}

/** モデルはこのフォルダに複製せず、ビルドのときにリポジトリから assets へ入れる。 */
abstract class CopyModels : DefaultTask() {
    @get:InputFile
    abstract val model: RegularFileProperty

    @get:InputFile
    abstract val shadow: RegularFileProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @get:Inject
    abstract val files: FileSystemOperations

    @TaskAction
    fun copy() {
        files.sync {
            from(model, shadow)
            into(outputDir)
        }
    }
}

val copyModels = tasks.register<CopyModels>("copyModels") {
    model = layout.projectDirectory.file("../../../models/graduate-mouse.glb")
    shadow = layout.projectDirectory.file("../../common/shadow.glb")
}

androidComponents {
    onVariants { variant ->
        variant.sources.assets?.addGeneratedSourceDirectory(copyModels, CopyModels::outputDir)
    }
}

dependencies {
    implementation(project(":shared"))
    implementation(libs.activity.compose)
}
