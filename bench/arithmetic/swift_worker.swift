import Foundation
import Dispatch
import Darwin

func mainWorker() throws {
 guard CommandLine.arguments.count == 6 else { throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"usage"]) }
 let args=Array(CommandLine.arguments.dropFirst())
 guard let n=Int(args[0]),let c=Int(args[1]),let runs=Int(args[2]),let warm=Int(args[3]),n>=0,c>=32,(c & (c-1)) == 0,runs>0,warm>=0 else { throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"invalid parameters"]) }
 let oracle=try String(contentsOfFile:args[4],encoding:.ascii)
 var buffers=[[UInt8](repeating:0,count:c),[UInt8](repeating:0,count:c),[UInt8](repeating:0,count:c)]
 var samples=[UInt64]();var result=""
 for iteration in 0..<(runs+warm) {
  for b in 0..<3 { buffers[b].withUnsafeMutableBufferPointer { $0.initialize(repeating:0) } }
  buffers[1][0]=1;var ai=0,bi=1,si=2,al=1,bl=1
  let start=DispatchTime.now().uptimeNanoseconds
  for _ in 0..<n { let l=max(al,bl);var carry:UInt32=0;for i in 0..<l { var v=carry;if i<al {v += UInt32(buffers[ai][i])};if i<bl {v += UInt32(buffers[bi][i])};carry=v>=10 ? 1:0;buffers[si][i]=UInt8(truncatingIfNeeded: v-(carry == 1 ? 10:0)) };var next=l;if carry != 0 {if next>=c {throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"insufficient capacity"])};buffers[si][next]=1;next += 1};let old=ai;ai=bi;bi=si;si=old;al=bl;bl=next }
  let elapsed=DispatchTime.now().uptimeNanoseconds-start
  result=String((0..<al).reversed().map{String(buffers[ai][$0])}.joined())
  guard result==oracle else {throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"oracle mismatch"])}
  if iteration>=warm {samples.append(elapsed)}
 }
 let obj:[String:Any]=["samples_ns":samples,"result":result,"capacity":c,"verified_iterations":runs+warm,"buffer_growths":0,"clock":"DispatchTime.now().uptimeNanoseconds"]
 let data=try JSONSerialization.data(withJSONObject:obj,options:[.sortedKeys]);print(String(decoding:data,as:UTF8.self))
}
do { try mainWorker() } catch { fputs("worker error: \(error.localizedDescription)\n",stderr);exit(1) }
