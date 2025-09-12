import threading
import sys,os,shutil,time,datetime
import catchments
import settings
import LogFile

optimization_rlock = threading.RLock()

class WatershedCalcThread(threading.Thread):
	def __init__(self,  aWatershed, aCalcLoop):
		super(WatershedCalcThread, self).__init__()
		self.watershed=aWatershed
		self.CalcLoop=aCalcLoop
		self.StartTime=time.time()
	def run(self):
		with optimization_rlock:
			self.StartTime=time.time()
			print(f"Starting calculation of watershed: {self.watershed.swat.SetupDIR}/Watersheds/{self.watershed.ProjectName()}/{self.watershed.swat.CaseDIR}")
			#print("job {0} started".format(self.watershed.id))
			#print("PartNr={0} \t NonOptPredCount={1} \t NonOptSuccCount={2}".format(self.watershed.PartNr,self.watershed.NonOptPredCount,self.watershed.NonOptSuccCount))	 
		FNULL = open(os.devnull, 'w')
		try:
			rc = self.watershed.CalculateBySWATPlus(PrepareInlets=True,MaxExeTime=3600, stdout=FNULL, stderr=sys.stderr)
			#LogFile.WriteScreen("Return code watershed:"+self.watershed.ProjectName()+" "+str(rc))
			#time.clock()-self.StartTime
		except Exception as e:
			FNULL.close()
			with optimization_rlock:
				self.watershed.isCalculated=False
				print(f"Error calculating  watershed {self.watershed.ProjectName()}: {e}")
		else:
			FNULL.close()
			with optimization_rlock:
				if rc is None:
					self.watershed.isCalculated=True
					print(("Finished calculation of watershed:"+self.watershed.ProjectName()))
				else:
					self.watershed.isCalculated=False
					print(f"Error calculating watershed {self.watershed.ProjectName()}: {rc}")

def getParts(watershedList):
		"""  
		Returns list with undependent watershed parts
		"""
		src=set(watershedList)
		observed=set()
		res=list()
		def Propagate(wshList,observed):
			wl=set()
			for wsh in wshList:
				for i in wsh.Successors:
					if (i not in observed)and(i in src):
						observed.add(i)
						wl.add(i)
				for i in wsh.Predecessors:
					if (i not in observed)and(i in src):
						observed.add(i)
						wl.add(i)
			return wl
		for wsh in src:
			if wsh not in observed:
				observed.add(wsh)
				res.append(set())
				pp=set(); pp.add(wsh)
				while len(pp)>0:
					res[-1].update(pp)
					pp=Propagate(pp,observed) 
			for i in range(len(res)):
				res[i]=list(res[i]) 
		return res

def getHierarchyLevels(project):
	"""
	return lists of dependancy hierarchy
	"""
	result=list()
	level=[]
	updw=set()
	for wsh in project.watersheds.values():
		if len(wsh.Predecessors)<1:
			level.append(wsh) 
	while len(level)>0:
		level1=[]
		level2=[]
		for wsh in level:
			if set(wsh.Predecessors).issubset(updw):
				updw.add(wsh)
				level1.append(wsh)
			else:
				level2.append(wsh)
		result.append(level1)
		level=getOneLevelDownstream(level1)
		level=list(set(level).union(set(level2)))
	return result 

def getOneLevelUpstream(watershedList):
	"""
	Returns one level upstream watersheads. Initial watershedList items excluded from result
	"""
	wshset=set()
	for wsh in watershedList:
		wshset.update(set(wsh.Predecessors))
	wshset=wshset.difference(set(watershedList))
	return list(wshset)

def getUpstream(watershedList):
	"""
	Returns upstream watershed with initial watershedList elements
	"""
	wshset=set()
	cwshset=set(watershedList)
	while len(cwshset)>0:
		wshset.update(cwshset)
		ccwshset=set()
		for wsh in cwshset:
			ccwshset.update(set(wsh.Predecessors))
		cwshset=ccwshset
	return list(wshset)

def getOneLevelDownstream(watershedList):
	"""
	Returns one level downstream watersheads. Initial watershedList items excluded from result
	"""
	wshset=set()
	for wsh in watershedList:
		wshset.update(set(wsh.Successors))
	wshset=wshset.difference(set(watershedList))
	return list(wshset)

def getDownstream(watershedList):
	"""
	Returns downstream watershed with initial watershedList elements
	"""
	wshset=set()
	cwshset=set(watershedList)
	while len(cwshset)>0:
		wshset.update(cwshset)
		ccwshset=set()
		for wsh in cwshset:
			ccwshset.update(set(wsh.Successors))
		cwshset=ccwshset
	return list(wshset)


class calculationLoop:
	"""
	object that can run through watersheds and do the calculations
	"""
	def __init__(self, project, watershednamelist = [], watershedSelection=[], calcdependencies = True, ThreadCount=4):
		""" 
		watershednamelist=None indicates that field wsh.Skip is predefined! 
		"""
		self._LoopSleep=0.1
		self.ThreadCount=ThreadCount
		self.project=project
		project.SetWatershedsDependencies()
		self.InterruptLoop=False
		self.StopReason=None
		self.WaterSheadsForOpt = []
		self.WaterSheadsInitlist = []
		self.WatershedSelection = dict([(it[0],(it[1],it[2])) for it in watershedSelection])
		if watershednamelist==None:
			self.WaterSheadsForOpt =[wsh for wsh in project.watersheds.values() if not wsh.Skip]
		else:
			self.WaterSheadsForOpt =[wsh for wsh in project.watersheds.values() if watershednamelist == [] or wsh.ProjectName() in watershednamelist]
		for ws in project.watersheds.values():
			#ws.swat = catchments.WatershedSWATSetup()
			info = self.WatershedSelection.get(ws.ProjectName())
			if info is not None:
				fineSetup = settings.SETUPDIRNAME.replace("coarse", "fine")
				coarseSetup = settings.SETUPDIRNAME.replace("fine", "coarse")
				ws.swat.SetupDIR = fineSetup if info[0] else coarseSetup
				ws.swat.CaseDIR = info[1]
			else:
				ws.swat.SetupDIR = settings.SETUPDIRNAME
				ws.swat.CaseDIR = settings.defaultCaseSubDir
		if calcdependencies:
			self.WaterSheadsForOpt=getUpstream(self.WaterSheadsForOpt)
		for wsh in self.project.watersheds.values():
			wsh.Skip=True
		for wsh in self.WaterSheadsForOpt:
			wsh.Skip=False
			self.WaterSheadsInitlist.append(wsh)
		
		LogFile.WriteScreen("Watersheds:"+",".join([wsh.ProjectName() for wsh in self.WaterSheadsForOpt]))

		#for each watershed fields are aded:PartNr, isOptim", NonOptPredCount, NonOptSuccCount
		for wsh in self.project.watersheds.values():
			wsh.PartNr=None	#independet graph part number	
			wsh.isCalculated=wsh.Skip #skip watershed from optimization
			wsh.NonOptPredCount=None #contains inflow watersheds count
			wsh.NonOptSuccCount=None #contains outflow watersheds count
		self.FillNonOptCount()
		self.FillPartNr()
		self.SortTaskList()

	def FillNonOptCount(self):
		def SetNonOptPredCountNode(aWatershed):
			c=0
			for wsh in aWatershed.Predecessors:
				if (not wsh.Skip)and(not wsh.isCalculated):
						c+=1 #+SetNonOptPredCountNode(wsh)
			aWatershed.NonOptPredCount=c 
			return c
			# if aWatershed.NonOptPredCount==None:
			# 	c=0
			# 	for wsh in aWatershed.Predecessors:
			# 		if (not wsh.Skip)and(not wsh.isCalculated):
			# 				c+=1 #+SetNonOptPredCountNode(wsh)
			# 	aWatershed.NonOptPredCount=c 
			# 	return c
			# else:
			# 	return aWatershed.NonOptPredCount
		def SetNonOptSuccCountNode(aWatershed):
			visited = set()
			nextLevel = []
			nextLevel1 = []
			for wsh in aWatershed.Successors:
				if not wsh.Skip:
					if wsh not in visited:
						nextLevel.append(wsh)
						visited.add(wsh)
			while len(nextLevel)>0:
				for w in nextLevel:
					for wsh in w.Successors:
						if wsh not in visited:
							nextLevel1.append(wsh)
							visited.add(wsh)
				nextLevel.clear() 
				l = nextLevel
				nextLevel = nextLevel1
				nextLevel1 = l
			c = len(visited)
			aWatershed.NonOptSuccCount=c
			return c
			# if aWatershed.NonOptSuccCount==None:
			# 	c=0
			# 	for wsh in aWatershed.Successors:
			# 		if not wsh.Skip:
			# 			if wsh not in visited:
			# 				nextLevel.append(wsh)
			# 			c+=SetNonOptSuccCountNode(wsh)+1
			# 	c = len(visited)
			# 	aWatershed.NonOptSuccCount=c
			# 	return c
			# else:
			# 	return aWatershed.NonOptSuccCount

		for wsh in self.project.watersheds.values():
			wsh.NonOptPredCount=wsh.NonOptSuccCount=None
		for wsh in self.project.watersheds.values():
			SetNonOptPredCountNode(wsh)
			SetNonOptSuccCountNode(wsh)

	def FillPartNr(self):
		"""  Asigne graph part number  to each watershed ("PartNr")
		"""
		def SetPartNrNode(aWatershed,PartNr):
			if (aWatershed.PartNr==None)and(not aWatershed.Skip):
				aWatershed.PartNr=PartNr
				for wsh in aWatershed.Successors:
					SetPartNrNode(wsh,PartNr)
				for wsh in aWatershed.Predecessors:
					SetPartNrNode(wsh,PartNr)
				return PartNr+1
			else:
				return PartNr		
		i=0
		for wsh in self.project.watersheds.values():
			i=SetPartNrNode(wsh,i)
		#print("Part count {0}".format(i))

	def SortTaskList(self):
		"""Sort watershead task list for optimal calculation.
		"""
		self.WaterSheadsForOpt=sorted(self.WaterSheadsForOpt,key=lambda x:(-x.NonOptPredCount,x.NonOptSuccCount))

	def getNextReadyForCalcWatershed(self):
		self.FillNonOptCount()
		self.SortTaskList()
		res = None
		if len(self.WaterSheadsForOpt)>0:
			res = self.WaterSheadsForOpt[-1]
			if res.NonOptPredCount>0:
				res = None
			else:
				del self.WaterSheadsForOpt[-1]
		return res

	# def start_1(self):
	# 	import multiprocessing
	# 	import time
	# 	import datetime
	# 	from threading import current_thread
	# 	import rx
	# 	from rx.scheduler import ThreadPoolScheduler
	# 	from rx import operators as ops
	# 	def onNextTask(ws):
	# 		if ws is None:
	# 			bs.on_completed()
	# 		else:
	# 			bs.next(self.getNextWatershed())
	# 	bs  = rx.subjects.BehaviorSubject(self.getNextWatershed())
		
	# 	optimal_thread_count = multiprocessing.cpu_count()//2
	# 	if optimal_thread_count<1:
	# 		optimal_thread_count = 1
	# 	pool_scheduler = ThreadPoolScheduler(optimal_thread_count)
	# 	# Create Process 1
	# 	bs.pipe(
	# 		ops.map(lambda s: CalculateWatershedBySWATPlus(s)), ops.subscribe_on(pool_scheduler)
	# 	).subscribe(
	# 		on_next=lambda s: print("PROCESS 1: {0} {1}".format(current_thread().name, s)),
	# 		on_error=lambda e: print(e),
	# 		on_completed=lambda: print("PROCESS 1 done!"),
	# 	)

	def calcStat(self):
		c,nc = 0,0
		for wsh in self.WaterSheadsInitlist:
			if wsh.isCalculated:
				c+=1
			else:
				nc +=1
		return c,nc

	def start(self,threadCreation=WatershedCalcThread): 
		""" starts optimization loop
		"""
		threads=[None for i in range(self.ThreadCount)]
		InitTaskCount = TaskCount0=TaskCount1=len(self.WaterSheadsForOpt)
		itCount=TaskDiff=0
		ActiveThreads = True
		self.InterruptLoop=False
		while TaskCount1>0 or ActiveThreads:
			ActiveThreads=False
			for threadnr in range(self.ThreadCount):
				NewThread=None
				with optimization_rlock:
					if (len(self.WaterSheadsForOpt)>0)and not self.InterruptLoop:
						if (threads[threadnr]==None)or(not threads[threadnr].isAlive()):
							wsh = self.getNextReadyForCalcWatershed()
							if wsh is None:
								threads[threadnr]=None
							else:
								threads[threadnr]=NewThread=threadCreation(wsh,self)
								ActiveThreads=True
							# self.FillNonOptCount()
							# self.SortTaskList()
							# wsh=self.WaterSheadsForOpt[-1]
							# if (wsh.NonOptPredCount==0):
							# 	del self.WaterSheadsForOpt[-1]
							# 	threads[threadnr]=NewThread=threadCreation(wsh,self)
							# 	ActiveThreads=True
							# else:
							# 	threads[threadnr]=None
					if (threads[threadnr]!=None)and(threads[threadnr].isAlive()):
						ActiveThreads=True
				if (NewThread!=None):
					NewThread.start()
			if ActiveThreads:
				TaskDiff=itCount=0
			TaskCount0=TaskCount1
			TaskCount1=len(self.WaterSheadsForOpt)
			if not ActiveThreads:
				itCount+=1
				TaskDiff+=TaskCount0-TaskCount1
			if (itCount==100)and(TaskDiff==0):
				self.StopReason="Have no watersheds ready to calculation"
				break
			time.sleep(self._LoopSleep)
			#print ",".join([str(threads[threadnr].isAlive()) if threads[threadnr]!=None else "None" for threadnr in range(self.ThreadCount)])
			#print  "--", ActiveThreads
		calcStat  = self.calcStat()
		if calcStat[1]==0:
			self.StopReason="Calculation is complete"
			print( "Calculation is complete!" )
		else:
			print( "Calculation is incomplete!")
			for wsh in self.WaterSheadsInitlist:
				if not wsh.isCalculated:
					print( f"Check watershed:{wsh.ProjectName()}")
