fn main() {
    println!("cargo:rerun-if-changed=Akis/akis.ico");
    println!("cargo:rerun-if-changed=installer/video.ico");
    println!("cargo:rerun-if-changed=akis.rc");
    let version = [
        concat!("AKIS_MAJOR=", env!("CARGO_PKG_VERSION_MAJOR")),
        concat!("AKIS_MINOR=", env!("CARGO_PKG_VERSION_MINOR")),
        concat!("AKIS_PATCH=", env!("CARGO_PKG_VERSION_PATCH")),
    ];
    embed_resource::compile("akis.rc", version)
        .manifest_required()
        .expect("Akış simgesi ve sürüm bilgileri derlenemedi");
}
