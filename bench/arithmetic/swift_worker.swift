import Foundation
import Dispatch
import Darwin

// Same loop as fibonacci() in src/swift/fib.swift: three separate arrays
// rotated with swap, UInt32 sum and carry. Buffers are preallocated, so the
// capacity check replaces the CLI's growth.
func kernel(_ n:Int,_ a:inout [UInt8],_ b:inout [UInt8],_ sum:inout [UInt8]) throws -> Int {
 let capacity=a.count
 var aLength=1,bLength=1
 for _ in 0..<n {
  var length=max(aLength,bLength)
  var carry:UInt32=0
  for i in 0..<length {
   let value=carry+(i<aLength ? UInt32(a[i]) : 0)+(i<bLength ? UInt32(b[i]) : 0)
   carry=value>=10 ? 1 : 0
   sum[i]=UInt8(truncatingIfNeeded: value-(carry != 0 ? 10 : 0))
  }
  if carry != 0 {
   guard length<capacity else { throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"insufficient capacity"]) }
   sum[length]=1
   length+=1
  }
  swap(&a,&b)
  swap(&b,&sum)
  aLength=bLength
  bLength=length
 }
 return aLength
}

func mainWorker() throws {
 guard CommandLine.arguments.count == 6 else { throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"usage"]) }
 let args=Array(CommandLine.arguments.dropFirst())
 guard let n=Int(args[0]),let c=Int(args[1]),let runs=Int(args[2]),let warm=Int(args[3]),n>=0,c>=32,(c & (c-1)) == 0,runs>0,warm>=0 else { throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"invalid parameters"]) }
 let oracle=try String(contentsOfFile:args[4],encoding:.ascii)
 var a=[UInt8](repeating:0,count:c),b=[UInt8](repeating:0,count:c),sum=[UInt8](repeating:0,count:c)
 var samples=[UInt64]();var result=""
 for iteration in 0..<(runs+warm) {
  for i in 0..<c { a[i]=0;b[i]=0;sum[i]=0 }
  b[0]=1
  let start=DispatchTime.now().uptimeNanoseconds
  let aLength=try kernel(n,&a,&b,&sum)
  let elapsed=DispatchTime.now().uptimeNanoseconds-start
  result=String((0..<aLength).reversed().map{String(a[$0])}.joined())
  guard result==oracle else {throw NSError(domain:"worker",code:1,userInfo:[NSLocalizedDescriptionKey:"oracle mismatch"])}
  if iteration>=warm {samples.append(elapsed)}
 }
 let obj:[String:Any]=["samples_ns":samples,"result":result,"capacity":c,"verified_iterations":runs+warm,"buffer_growths":0,"clock":"DispatchTime.now().uptimeNanoseconds"]
 let data=try JSONSerialization.data(withJSONObject:obj,options:[.sortedKeys]);print(String(decoding:data,as:UTF8.self))
}
do { try mainWorker() } catch { fputs("worker error: \(error.localizedDescription)\n",stderr);exit(1) }
