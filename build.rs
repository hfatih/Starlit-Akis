fn main() {
    println!("cargo:rerun-if-changed=Akis/akis.ico");
    println!("cargo:rerun-if-changed=akis.rc");
    embed_resource::compile("akis.rc", embed_resource::NONE)
        .manifest_required()
        .expect("Akış simgesi derlenemedi");
}
