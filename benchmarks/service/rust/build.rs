use std::{env,path::PathBuf,process::Command};
fn main(){
    let d=PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let file=d.join("lookup.o");
    let cc=env::var("CC").unwrap_or_else(|_|"cc".to_string());
    assert!(Command::new(cc).args(["-std=c11","-O3","-c","../lookup.c","-o"]).arg(&file).status().unwrap().success());
    println!("cargo:rustc-link-arg={}",file.display());
    println!("cargo:rustc-link-lib=sqlite3");
    println!("cargo:rerun-if-changed=../lookup.c");
}
