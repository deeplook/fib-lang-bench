// Worker-local copy of the src/rust/fib.rs digit loop (u32 sum and carry, see
// docs/TUNING.md); keep it in step with the CLI.
use std::{env,fs,io::{self,Write},time::Instant};
fn fail()->!{eprintln!("error: invalid worker request or arithmetic failure");std::process::exit(1)}
fn parse(s:&str)->u64{s.parse().unwrap_or_else(|_|fail())}
fn main(){
 let a:Vec<String>=env::args().skip(1).collect();if a.len()!=5{fail()}
 let n=parse(&a[0]);let cap=parse(&a[1]) as usize;let runs=parse(&a[2]);let warm=parse(&a[3]);
 if cap<32||!cap.is_power_of_two()||runs==0||runs>usize::MAX as u64||warm>usize::MAX as u64{fail()}
 let oracle=fs::read(&a[4]).unwrap_or_else(|_|fail());if oracle.is_empty()||oracle.iter().any(|b|!b.is_ascii_digit()){fail()}
 let mut x=vec![0u8;cap];let mut y=vec![0u8;cap];let mut z=vec![0u8;cap];y[0]=1;let(mut lx,mut ly);
 let execute=|x:&mut Vec<u8>,y:&mut Vec<u8>,z:&mut Vec<u8>,lx:&mut usize,ly:&mut usize|->bool{
 for _ in 0..n {let mut len=(*lx).max(*ly);if len>=cap{return false}let mut c=0u32;for i in 0..len{let v=c+if i<*lx{u32::from(x[i])}else{0}+if i<*ly{u32::from(y[i])}else{0};c=u32::from(v>=10);z[i]=(v-if c>0{10}else{0}) as u8;}if c>0{z[len]=1;len+=1}std::mem::swap(x,y);std::mem::swap(y,z);*lx=*ly;*ly=len;}true};
 let result=|x:&[u8],lx:usize|->Vec<u8>{x[..lx].iter().rev().map(|d|b'0'+d).collect()};let mut verified=0;
 for _ in 0..warm {x.fill(0);y.fill(0);z.fill(0);y[0]=1;lx=1;ly=1;if !execute(&mut x,&mut y,&mut z,&mut lx,&mut ly)||result(&x,lx)!=oracle{fail()}verified+=1;}
 let mut samples=Vec::new();let mut final_result=Vec::new();for _ in 0..runs{x.fill(0);y.fill(0);z.fill(0);y[0]=1;lx=1;ly=1;let start=Instant::now();let ok=execute(&mut x,&mut y,&mut z,&mut lx,&mut ly);let elapsed=start.elapsed().as_nanos();if !ok{fail()}samples.push(elapsed);final_result=result(&x,lx);if final_result!=oracle{fail()}verified+=1;}
 let mut out=io::stdout().lock();write!(out,"{{\"samples_ns\":{:?},\"result\":\"{}\",\"capacity\":{},\"verified_iterations\":{},\"buffer_growths\":0,\"clock\":\"std::time::Instant\"}}\n",samples,String::from_utf8(final_result).unwrap(),cap,verified).unwrap_or_else(|_|fail());
}