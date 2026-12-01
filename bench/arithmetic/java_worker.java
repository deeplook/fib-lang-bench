import java.io.*;
import java.nio.file.*;

// The kernel mirrors src/java/Fib.java exactly: buffers in one byte[][]
// rotated by index, conditional expressions. HotSpot's C2 compiles this shape
// about 2x faster than the alternatives (see docs/TUNING.md); keep it in step
// with the CLI.
final class FibArithmetic {
 static int kernel(int n, byte[][] x, int[] lens) { int ai=0,bi=1,si=2,al=1,bl=1; x[0][0]=0;x[1][0]=1; for(int z=0;z<n;z++){int l=Math.max(al,bl),carry=0;for(int i=0;i<l;i++){int v=carry+(i<al?x[ai][i]:0)+(i<bl?x[bi][i]:0);carry=v>=10?1:0;x[si][i]=(byte)(v-(carry==1?10:0));}if(carry!=0){if(l==x[0].length)return -1;x[si][l++]=1;}int t=ai;ai=bi;bi=si;si=t;al=bl;bl=l;} lens[0]=al; return ai; }
 static String decimal(byte[] a,int n){StringBuilder b=new StringBuilder(n);for(int i=n-1;i>=0;i--)b.append((char)('0'+a[i]));return b.toString();}
 public static void main(String[] args){try{if(args.length!=5)throw new Exception("usage");int n=Integer.parseInt(args[0]),c=Integer.parseInt(args[1]),r=Integer.parseInt(args[2]),w=Integer.parseInt(args[3]);if(n<0||c<32||(c&(c-1))!=0||r<1||w<0)throw new Exception("invalid parameters");String oracle=Files.readString(Path.of(args[4]));byte[][] x={new byte[c],new byte[c],new byte[c]};long[] samples=new long[r];String result="";int[] len={0};for(int k=0;k<r+w;k++){long start=System.nanoTime();int ai=kernel(n,x,len);long elapsed=System.nanoTime()-start;if(ai<0)throw new Exception("insufficient capacity");result=decimal(x[ai],len[0]);if(!result.equals(oracle))throw new Exception("oracle mismatch");if(k>=w)samples[k-w]=elapsed;}StringBuilder j=new StringBuilder("{\"samples_ns\":[");for(int i=0;i<r;i++){if(i>0)j.append(',');j.append(samples[i]);}j.append("],\"result\":\"").append(result).append("\",\"capacity\":").append(c).append(",\"verified_iterations\":").append(r+w).append(",\"buffer_growths\":0,\"clock\":\"System.nanoTime\"}");System.out.println(j);}catch(Throwable e){System.err.println("worker error: "+e.getMessage());System.exit(1);}}
}
