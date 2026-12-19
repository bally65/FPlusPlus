// Reference only, compiled independently. All arguments are naturally aligned,
// non-overlapping buffers owned by the same Fortran caller as the C++ kernels.
#[no_mangle]
pub extern "C" fn r_map(x: &[f32; 65539], y: &[f32; 65539], z: &mut [f32; 65539]) {
    for i in 0..65539 {
        let value = 1.25 * x[i] - 0.75 * y[i] + 0.125;
        z[i] = if value > 0.0 { value } else { 0.0 };
    }
}
#[no_mangle]
pub extern "C" fn r_dot(x: &[f32; 65539], y: &[f32; 65539], z: &mut f32) {
    let mut sum = 0.0;
    for i in 0..65539 { sum += x[i] * y[i]; }
    *z = sum;
}
#[no_mangle]
pub extern "C" fn r_map64(x: &[f64; 32771], y: &[f64; 32771], z: &mut [f64; 32771]) {
    for i in 0..32771 { z[i] = (x[i]+y[i])*(x[i]-y[i]); }
}
#[no_mangle]
pub extern "C" fn r_bias(x: &[[f32; 129]; 512], y: &[f32; 129], z: &mut [[f32; 129]; 512]) {
    for i in 0..512 {
        for j in 0..129 {
            let value=x[i][j]+y[j];
            z[i][j]=if value>0.0 { value } else { 0.0 };
        }
    }
}
#[no_mangle]
pub extern "C" fn r_permute(x: &[[[f32; 35]; 32]; 8], y: &[[[f32; 32]; 35]; 8],
                             z: &mut [[[f32; 32]; 35]; 8]) {
    for l in 0..8 {
        for i in 0..32 {
            for j in 0..35 { z[l][j][i]=x[l][i][j]+y[l][j][i]; }
        }
    }
}
macro_rules! rows {
    ($name:ident,$t:ty,$m:expr,$k:expr,$n:expr) => {
        #[no_mangle]
        pub extern "C" fn $name(x: &[[$t; $k]; $m], y: &[[$t; $n]; $k], z: &mut [[$t; $n]; $m]) {
            for i in 0..$m {
                z[i].fill(0.0);
                for k in 0..$k {
                    let l=x[i][k];
                    for j in 0..$n { z[i][j]+=l*y[k][j]; }
                }
            }
        }
    }
}
macro_rules! tiled {
    ($name:ident,$t:ty,$n:expr,$h:expr,$w:expr) => {
        #[no_mangle]
        pub extern "C" fn $name(x: &[[$t; $n]; $n], y: &[[$t; $n]; $n], z: &mut [[$t; $n]; $n]) {
            for i in (0..$n).step_by($h) {
                for j in (0..$n).step_by($w) {
                    let mut tile=[ [0.0; $w]; $h ];
                    for k in 0..$n {
                        for r in 0..$h {
                            let l=x[i+r][k];
                            for c in 0..$w { tile[r][c]+=l*y[k][j+c]; }
                        }
                    }
                    for r in 0..$h { z[i+r][j..j+$w].copy_from_slice(&tile[r]); }
                }
            }
        }
    }
}
rows!(r_row32,f32,128,128,128);
rows!(r_row64,f64,96,96,96);
rows!(r_gemm_tail,f32,31,47,35);
rows!(r_batch,f32,504,48,35);
tiled!(r_gemm32,f32,128,4,16);
tiled!(r_gemm64,f64,96,4,16);
tiled!(r_alt32,f32,128,8,8);
tiled!(r_alt64,f64,96,2,16);
