import org.gradle.api.tasks.Sync

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.chaquopy)
}

val nlgAbis = (findProperty("nlgAbis") as String).split(",").map { it.trim() }.filter { it.isNotEmpty() }
val nlgPythonVersion = findProperty("nlgPythonVersion") as String

android {
    namespace = "com.neurallinkgame.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.neurallinkgame.app"
        minSdk = 24 // mínimo exigido pelo Chaquopy 17
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        ndk { abiFilters += nlgAbis }
    }

    buildTypes {
        release {
            isMinifyEnabled = false // assinatura/otimização de release: pendente (Fase 24)
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }
}

// Núcleo Python: copia o pacote Python (somente núcleo, sem interface) para o APK.
// A fronteira é garantida por scripts/check_core_boundaries.py.
val nlgPythonStaging = layout.buildDirectory.dir("nlg-python")
val syncNlgPython by tasks.registering(Sync::class) {
    from(rootProject.projectDir.resolve("../src"))
    into(nlgPythonStaging)
    exclude("**/__pycache__/**", "**/*.pyc", "**/*.egg-info/**")
}
tasks.named("preBuild") { dependsOn(syncNlgPython) }
tasks.matching { it.name.endsWith("PythonSources") }.configureEach {
    dependsOn(syncNlgPython)
}

chaquopy {
    defaultConfig {
        version = nlgPythonVersion
        // O núcleo não tem dependências de terceiros (pyproject: dependencies = []).
    }
    sourceSets {
        getByName("main") { srcDir(nlgPythonStaging) }
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.foundation)
    implementation(libs.androidx.compose.material3)
    implementation(libs.kotlinx.coroutines.android)
    testImplementation("junit:junit:4.13.2")
}
