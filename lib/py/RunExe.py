
import time, sys, os
import subprocess

ErrorStrings={}

def CompleteFnName(Level=0):
	fr=sys._getframe(0)
	lv=0
	while (fr!=None)and(lv<Level):
		lv=lv+1
		fr=fr.f_back	
	nn=[]
	while fr!=None:
		(dirN,FileN)=os.path.split(fr.f_code.co_filename)
		FLN=fr.f_lineno
		prev=fr.f_back
		if (FileN!="<string>"):
			if (fr.f_code.co_name=="<module>"):
				nn.append("%s[%d]"%(FileN,FLN))
			else:
				nn.append("%s:%s[%d]"%(fr.f_code.co_name,FileN,FLN))
		#if(prev==None):
		#	nn.append(FLN)
		#	nn.append(FileN)
		fr=prev
	#nn.reverse()
	return "|".join(nn)

def CallStack(Level=0):
	fr=sys._getframe(0)
	lv=0
	while (fr!=None)and(lv<Level):
		lv=lv+1
		fr=fr.f_back
	
	res=list()
	while fr!=None:
		(dirN,FileN)=os.path.split(fr.f_code.co_filename)
		FLN=fr.f_lineno
		prev=fr.f_back
		if (FileN!="<string>"):
			if (fr.f_code.co_name=="<module>"):
				res.append((None,FileN,FLN))
			else:
				res.append((fr.f_code.co_name,FileN,FLN))
		fr=prev
	return res

def CheckErrorsAndExceptins(ErroCode,Verbose=True,Level=2):
	functionName=CompleteFnName(Level)
	if ErroCode!=0 :
		raise BaseException("Error in %s:%s"%(functionName,ErrorStrings.get(ErroCode)));
	#else:
		#if Verbose:
			#dt=datetime.datetime.now()
			#sys.stderr.write("%s \t Ok %d:%d:%d \n"%(functionName,dt.hour,dt.minute,dt.second))
			
def RunUtil(ExePath="", parameters="", MaxExeTime=3600,cwd=None,stdout=sys.stdout, stderr=sys.stderr):
	"Funkcija, kas Python vide palaiz .exe programmas."
	res=0
	comandLine="\""+os.path.abspath(ExePath)+"\" "+parameters
	print("COMMANDLINE:",comandLine)
	t0=time.time()
	p = subprocess.Popen(comandLine,stdout=stdout, stderr=stderr,cwd=cwd)
	#p = subprocess.Popen(comandLine, stdout=subprocess.PIPE, stderr=sys.stderr)
	while (p.poll() is None):
		dt = time.time() - t0
		if (dt > MaxExeTime) & (p.poll() is None):
			p.terminate()
			sys.stderr.write("Timed out \t Ok<br>\n")
			res = 1
			break
		time.sleep(0.02)
	if (res == 0):
		res = p.returncode
	#CheckErrorsAndExceptins(res, Level=3)
	return res;
	
def RunExecutable(comandLine, MaxExeTime=3600,cwd=None,stdout=sys.stdout, stderr=sys.stderr ):
	res=None
	#time.sleep(0.02)
	#t0=time.time()
	p = subprocess.Popen(comandLine,stdout=stdout, stderr=stderr,cwd=cwd)
	#p = subprocess.Popen(comandLine, stdout=subprocess.PIPE, stderr=sys.stderr)
	try:
		res = p.wait(timeout=MaxExeTime)
	except subprocess.TimeoutExpired:
		sys.stderr.write("Timed out \n")
		res = "timed out"
		res =f"SWAT+ error: timed out" if res!=0 else None
	except Exception as e:
		sys.stderr.write("Unexpected error:{e}\n")
		res = -999
	else:
		if res==0:
			res = None
	return res;
