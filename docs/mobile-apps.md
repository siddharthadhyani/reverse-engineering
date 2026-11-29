# Mobile apps

Android and iOS apps are archives around bytecode and one or more native
libraries. The desktop method still applies; the difference is that the runtime
owns the process, so hooks and metadata matter more than raw disassembly.

Analyse apps you built, apps you are authorised to test, or apps whose licence
allows it. Bypassing another product's protections is a separate question from
reading its code; see `ethics-and-legal.md`.

## Android: open the archive first

An APK is a ZIP. List it before extracting, and note the pieces that matter:

```bash
unzip -l app.apk
#   classes.dex, classes2.dex ...   bytecode, one file per 64K methods
#   lib/arm64-v8a/*.so              native libraries
#   res/, resources.arsc            resources, often with interesting strings
#   AndroidManifest.xml             binary XML, not text
#   META-INF/                       v1 signature; v2/v3 live in the ZIP footer
```

```bash
apkanalyzer manifest print app.apk        # readable manifest, no extraction
aapt2 dump xmltree app.apk --file AndroidManifest.xml
apktool d app.apk -o out                  # smali + decoded resources
```

`AndroidManifest.xml` gives the package name, launcher activity, permissions,
exported components, and `android:debuggable`. The last one decides whether
`run-as` and a non-root Frida setup are possible.

### DEX and decompilation

```bash
jadx -d out app.apk                 # Java-like output, best first pass
jadx --show-bad-code -d out app.apk # obfuscated / partially broken methods
dexdump -d classes.dex | less       # ground truth when jadx is creative
baksmali d classes.dex -o smali/    # smali, for reading and patching
```

Kotlin apps carry a `kotlin.Metadata` annotation with enough type information to
recover names, and jadx uses it. Obfuscated code (R8/ProGuard) loses original
names but keeps the structure: string constants, API calls, and control flow are
still there.

### Native libraries

JNI ties Java methods to native functions in two ways:

| Binding | What the library shows |
| --- | --- |
| static naming | `Java_com_example_Main_check` as an exported symbol |
| `RegisterNatives` | a table of `{name, signature, function pointer}` built in `JNI_OnLoad` |

With `RegisterNatives` the names exist only in that table, so the exported symbols
are unhelpful. Find `JNI_OnLoad`, follow the call through the `JNIEnv` function
table, and read the array it passes. From there the function pointer gives the
real address of each Java-visible method.

Then treat the `.so` as any ELF arm64 binary: `scripts/elf_symbols.py`,
`scripts/elf_segments.py`, Ghidra with the AArch64 language, and JNI signatures
(`(ILjava/lang/String;)Z`) as a guide to argument types.

### At runtime

```bash
frida-ps -U                                  # processes on the device
frida -U -f com.example.app -l hook.js       # spawn and inject
frida-trace -U -f com.example.app -i "open*" # trace native calls by pattern
```

```javascript
Java.perform(function () {
  var Main = Java.use('com.example.Main');
  Main.check.implementation = function (s) {
    console.log('check(' + s + ')');
    var r = this.check(s);          // call the original
    console.log('-> ' + r);
    return r;
  };
});
```

`objection -g com.example.app explore` wraps the common cases: `android sslpinning
disable`, `android root disable`, `android hooking list activities`.

### Certificates and integrity checks

- **Pinning** appears as `CertificatePinner` (OkHttp), a custom `TrustManager`, or
  a `<pin-set>` in `res/xml/network_security_config.xml`. A proxy CA that the app
  rejects is evidence of pinning, not a broken proxy.
- **Root and emulator checks** read `Build.FINGERPRINT`, `Build.TAGS`, look for
  `su` on `PATH`, or inspect `/proc/self/maps` for injected libraries. Native
  checks often use `access()`/`stat()` and are easy to spot in a disassembly.
- **Play Integrity / SafetyNet** is verified on the server, so patching the client
  response does not help. Treat it as a protocol boundary, not a client check.

All of these are bypassable on a device you control. The point of finding them is
to know which findings depend on the bypass, and to report that dependency.

## iOS: archive, Mach-O, metadata

An IPA is a ZIP with `Payload/<Name>.app`, and the app directory contains the main
Mach-O plus frameworks and resources.

```bash
unzip -l app.ipa
plutil -p Payload/App.app/Info.plist
codesign -d --entitlements :- Payload/App.app     # entitlements and team ID
otool -L Payload/App.app/App                      # linked frameworks
nm -gU Payload/App.app/App | head                 # exported symbols
```

App Store binaries are FairPlay-encrypted: `LC_ENCRYPTION_INFO` has a non-zero
`cryptid`, and the text segment is only decrypted by the device at load time.
Reading those requires a jailbroken device or a decrypted copy you are entitled to
have. Builds you compile yourself are not encrypted, which is why practice starts
there.

### Objective-C and Swift

| Data | Where | Recovery |
| --- | --- | --- |
| class and method names | `__objc_classlist`, `__objc_methname` | `class-dump`, `otool -ov` |
| Swift types and functions | `$s`-mangled symbols, `__swift5_*` sections | `swift demangle`, `nm -nm` |
| selectors used at call sites | `objc_msgSend` with a selector reference | read the `__objc_selrefs` entry |

Swift name mangling encodes module, type and argument labels, so a stripped Swift
binary is far more readable than a stripped C++ one. Demangle a sample early: the
names tell you the architecture of the app before you read any code.

### Runtime on iOS

Frida works on jailbroken devices and on debug builds via `frida-gadget`.
`objection` has an iOS mode for keychain dumps and pinning bypass. On a
non-jailbroken device, dynamic analysis is limited to what the app exposes and
what you can observe through a proxy.

## Cross-platform frameworks

| Framework | Tell | Approach |
| --- | --- | --- |
| Flutter | `lib/libapp.so`, `libflutter.so` | Dart AOT snapshot; `blutter` recovers structure, not source |
| React Native | `assets/index.android.bundle` | Hermes bytecode (`c6 1f bc 03`) or plain JS; `hbctool` for Hermes |
| Unity | `libil2cpp.so`, `assets/bin/Data/Managed/Metadata/global-metadata.dat` | Il2CppDumper, then symbols in Ghidra |
| Xamarin | `assemblies/*.dll` | .NET route: ILSpy, `monodis` |
| Cordova | `assets/www/` | plain HTML/JS, often with source maps left in |

These matter because the interesting logic is rarely where the framework expects
it: a React Native app may keep its real checks in a native module, and a Unity
game may put them in `libil2cpp.so` rather than in the C# assemblies.

## A workable order

1. Manifest (Android) or Info.plist plus entitlements (iOS): permissions and
   capabilities narrow everything else.
2. Strings, from `resources.arsc`, `.rodata` and `__cstring`: URLs, API keys,
   feature flags.
3. Decompile the managed layer and look for network and crypto calls.
4. Only then open native libraries, guided by the JNI table or the Swift names.
5. Run it, hooked, and confirm each static claim with an observed call.
6. Record the app version and build number. Mobile behaviour changes between
   releases, and a finding without a version is not reproducible.
