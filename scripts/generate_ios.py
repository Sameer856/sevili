"""Generate the dependency-free Xcode project and shared role schemes."""

from pathlib import Path
import hashlib
import json
import plistlib
import shutil

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / "mobile/ios"
PROJECT = IOS / "Sevili.xcodeproj"
PROJECT.mkdir(parents=True, exist_ok=True)


def uid(value):
    return hashlib.sha256(value.encode()).hexdigest()[:24].upper()


def q(value):
    return json.dumps(value)


objects = []


def obj(key, value):
    objects.append(f"{uid(key)} = {{ {value} }};")
    return uid(key)


swift = obj(
    "swift",
    'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = SeviliApp.swift; sourceTree = "<group>";',
)
assets = obj(
    "assets",
    'isa = PBXFileReference; lastKnownFileType = folder.assetcatalog; path = Assets.xcassets; sourceTree = "<group>";',
)
products = []
targets = []
for role, label in [
    ("elderly", "Sevili Companion"),
    ("caregiver", "Sevili Caregiver"),
    ("family", "Sevili Family"),
]:
    name = "Sevili" + role.capitalize()
    plist = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": label,
        "CFBundleExecutable": "$(EXECUTABLE_NAME)",
        "CFBundleIdentifier": "$(PRODUCT_BUNDLE_IDENTIFIER)",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": label,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "0.3.0",
        "CFBundleVersion": "1",
        "SeviliRole": role,
        "LSRequiresIPhoneOS": True,
        "UILaunchScreen": {},
        "NSMicrophoneUsageDescription": "With your consent, Sevili sends audio to your household care server for voice updates and sound observations.",
        "NSLocalNetworkUsageDescription": "Connect to your household Sevili care server on your local network.",
        "UISupportedInterfaceOrientations": [
            "UIInterfaceOrientationPortrait",
            "UIInterfaceOrientationPortraitUpsideDown",
            "UIInterfaceOrientationLandscapeLeft",
            "UIInterfaceOrientationLandscapeRight",
        ],
        "UIApplicationSceneManifest": {"UIApplicationSupportsMultipleScenes": False},
    }
    (IOS / "Sevili" / f"{role}-Info.plist").write_bytes(plistlib.dumps(plist))
    icon = IOS / "Sevili/Assets.xcassets" / (role + "Icon.appiconset")
    icon.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / f"frontend/public/icons/{role}-512.png", icon / "icon.png")
    # Xcode supports a single universal 1024 image for recent iOS targets.
    # Image is generated at the required size below with the same code-native mark.
    (icon / "Contents.json").write_text(
        json.dumps(
            {
                "images": [
                    {
                        "filename": "icon.png",
                        "idiom": "universal",
                        "platform": "ios",
                        "size": "1024x1024",
                    }
                ],
                "info": {"author": "xcode", "version": 1},
            }
        )
    )
    product = obj(
        role + "product",
        f"isa = PBXFileReference; explicitFileType = wrapper.application; path = {name}.app; sourceTree = BUILT_PRODUCTS_DIR;",
    )
    products.append(product)
    source_build = obj(role + "source", f"isa = PBXBuildFile; fileRef = {swift};")
    asset_build = obj(role + "assetbuild", f"isa = PBXBuildFile; fileRef = {assets};")
    sources = obj(
        role + "sources",
        f"isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({source_build}); runOnlyForDeploymentPostprocessing = 0;",
    )
    resources = obj(
        role + "resources",
        f"isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({asset_build}); runOnlyForDeploymentPostprocessing = 0;",
    )
    frameworks = obj(
        role + "frameworks",
        "isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;",
    )
    configs = []
    for mode in ["Debug", "Release"]:
        configs.append(
            obj(
                role + mode,
                f"""isa = XCBuildConfiguration; name = {mode}; buildSettings = {{
            PRODUCT_BUNDLE_IDENTIFIER = care.sevili.{role}; PRODUCT_NAME = {name};
            INFOPLIST_FILE = Sevili/{role}-Info.plist; SWIFT_VERSION = 5.0;
            IPHONEOS_DEPLOYMENT_TARGET = 16.0; TARGETED_DEVICE_FAMILY = "1,2";
            SDKROOT = iphoneos; SUPPORTED_PLATFORMS = "iphoneos iphonesimulator";
            CODE_SIGN_STYLE = Automatic; ASSETCATALOG_COMPILER_APPICON_NAME = {role}Icon;
            GENERATE_INFOPLIST_FILE = NO; SWIFT_OPTIMIZATION_LEVEL = {q("-Onone" if mode == "Debug" else "-O")};
        }};""",
            )
        )
    configlist = obj(
        role + "configs",
        f"isa = XCConfigurationList; buildConfigurations = ({','.join(configs)}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;",
    )
    target = obj(
        role + "target",
        f'isa = PBXNativeTarget; buildConfigurationList = {configlist}; buildPhases = ({sources},{frameworks},{resources}); buildRules = (); dependencies = (); name = {name}; productName = {name}; productReference = {product}; productType = "com.apple.product-type.application";',
    )
    targets.append(target)
    schemes = PROJECT / "xcshareddata/xcschemes"
    schemes.mkdir(parents=True, exist_ok=True)
    ref = f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{target}" BuildableName="{name}.app" BlueprintName="{name}" ReferencedContainer="container:Sevili.xcodeproj" />'
    (schemes / f"{name}.xcscheme").write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?><Scheme LastUpgradeVersion="1600" version="1.3"><BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{ref}</BuildActionEntry></BuildActionEntries></BuildAction><LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{ref}</BuildableProductRunnable></LaunchAction><ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/></Scheme>"""
    )
sourcegroup = obj(
    "sourcegroup",
    f'isa = PBXGroup; children = ({swift},{assets}); path = Sevili; sourceTree = "<group>";',
)
productgroup = obj(
    "productgroup",
    f'isa = PBXGroup; children = ({",".join(products)}); name = Products; sourceTree = "<group>";',
)
maingroup = obj(
    "maingroup",
    f'isa = PBXGroup; children = ({sourcegroup},{productgroup}); sourceTree = "<group>";',
)
configs = [
    obj(
        "project" + mode,
        f"isa = XCBuildConfiguration; name = {mode}; buildSettings = {{ CLANG_ENABLE_MODULES = YES; }};",
    )
    for mode in ("Debug", "Release")
]
configlist = obj(
    "projectconfigs",
    f"isa = XCConfigurationList; buildConfigurations = ({','.join(configs)}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;",
)
project = obj(
    "project",
    f'isa = PBXProject; attributes = {{ LastUpgradeCheck = 1600; }}; buildConfigurationList = {configlist}; compatibilityVersion = "Xcode 14.0"; developmentRegion = en; knownRegions = (en,Base); mainGroup = {maingroup}; productRefGroup = {productgroup}; projectDirPath = ""; projectRoot = ""; targets = ({",".join(targets)});',
)
(PROJECT / "project.pbxproj").write_text(
    "// !$*UTF8*$!\n{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {\n"
    + "\n".join(objects)
    + "\n}; rootObject = "
    + project
    + "; }\n"
)
# Generate opaque 1024px brand icons without a third-party image dependency.
import struct, zlib

for role, color in [
    ("elderly", (109, 68, 190)),
    ("caregiver", (26, 126, 119)),
    ("family", (188, 75, 114)),
]:
    pixels = bytearray()
    for y in range(1024):
        pixels.append(0)
        for x in range(1024):
            bar = any(
                abs(x - cx) < 28 and abs(y - 512) < h
                for cx, h in [(300, 80), (406, 170), (512, 260), (618, 170), (724, 80)]
            )
            pixels.extend((255, 255, 255) if bar else color)

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )
    (IOS / f"Sevili/Assets.xcassets/{role}Icon.appiconset/icon.png").write_bytes(png)
print("Generated three shared Xcode schemes and role icons.")
