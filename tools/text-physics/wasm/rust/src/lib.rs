#![no_std]

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    core::arch::wasm32::unreachable()
}

const MAX_BODIES: usize = 64;
const MAX_FRAMES: usize = 600;
const BODY: usize = 8;
const SUBSTEPS: i32 = 4;

static mut BODIES: [f32; MAX_BODIES * BODY] = [0.0; MAX_BODIES * BODY];
static mut TRACK: [f32; MAX_BODIES * MAX_FRAMES * 3] = [0.0; MAX_BODIES * MAX_FRAMES * 3];

#[no_mangle]
pub extern "C" fn bodies_ptr() -> *mut f32 {
    unsafe { core::ptr::addr_of_mut!(BODIES).cast() }
}

#[no_mangle]
pub extern "C" fn track_ptr() -> *mut f32 {
    unsafe { core::ptr::addr_of_mut!(TRACK).cast() }
}

#[no_mangle]
pub extern "C" fn frame_stride() -> i32 {
    MAX_FRAMES as i32
}

#[no_mangle]
pub extern "C" fn simulate(n: i32, frames: i32, fps: f32, gravity: f32, bounce: f32, floor_y: f32, left: f32, right: f32, walls: i32) -> i32 {
    let n = n.clamp(0, MAX_BODIES as i32) as usize;
    let frames = frames.clamp(1, MAX_FRAMES as i32) as usize;
    let dt = 1.0 / fps.max(1.0);
    let h = dt / SUBSTEPS as f32;
    let bodies = unsafe { &*core::ptr::addr_of!(BODIES) };
    let track = unsafe { &mut *core::ptr::addr_of_mut!(TRACK) };
    for i in 0..n {
        let b = &bodies[i * BODY..i * BODY + BODY];
        let (hw, hh, ox, oy, delay, spin) = (b[2], b[3], b[4], b[5], b[6], b[7]);
        let (mut x, mut y) = (b[0] + ox, b[1] + oy);
        let mut vx = ((i * 37) % 11) as f32 * 12.0 - 60.0;
        let mut vy = 0.0f32;
        let mut angle = 0.0f32;
        let mut av = if i % 2 == 1 { -spin } else { spin };
        for f in 0..frames {
            if f as f32 * dt >= delay {
                for _ in 0..SUBSTEPS {
                    vy += gravity * h;
                    x += vx * h;
                    y += vy * h;
                    angle += av * h;
                    if y + hh > floor_y {
                        y = floor_y - hh;
                        if vy > 0.0 {
                            vy = -vy * bounce;
                        }
                        if vy.abs() < gravity * h * 2.0 {
                            vy = 0.0;
                        }
                        vx *= 0.85;
                        av *= bounce * 0.6;
                    }
                    if walls != 0 {
                        if x - hw < left {
                            x = left + hw;
                            vx = -vx * bounce;
                        }
                        if x + hw > right {
                            x = right - hw;
                            vx = -vx * bounce;
                        }
                    }
                    if vy == 0.0 && y + hh >= floor_y - 0.5 {
                        angle *= 0.92;
                        av *= 0.8;
                    }
                }
            }
            let out = (i * MAX_FRAMES + f) * 3;
            track[out] = x - ox;
            track[out + 1] = y - oy;
            track[out + 2] = angle;
        }
    }
    frames as i32
}
