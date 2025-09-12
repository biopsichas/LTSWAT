# -*- coding: utf-8 -*-
import random
import pickle
import copy
import SettingsHelper
import tableofcolumn

def SavePyObject(pythonObject,FileName):
	pkl_file = open(FileName, 'wb');pickle.dump(pythonObject, pkl_file); pkl_file.close()

def LoadPyObject(FileName):
	pkl_file = open(FileName, 'rb'); pythonObject = pickle.load(pkl_file);  pkl_file.close(); return pythonObject

#============================================================================================================
class RowBlock:
	def __init__(self):
		self.CostRange=[0.0,0.0]
		self.dNLoadRange=[0,0]
		self.OptdN=[]
		self.OptdNc=[]
		self.dNCLoad=0.0
		self.dNLoad=0.0
		self.CostOptdN=0.0
		self.CostOptdNC=0.0
#============================================================================================================
class DataCell:
	def __init__(self,Cost, dNLoad,dNCLoad, rowNr,ColNr,isValid):
		self.Cost, self.dNLoad,self.dNCLoad, self.rowNr,self.ColNr,self.isValid=Cost, dNLoad,dNCLoad, rowNr,ColNr,isValid
#============================================================================================================  
class ParetoCurve:
	def __init__(self,HRUlist=None):
		rb=RowBlock()
		self.Blocks=[rb]
		self.TableSortedByRow=False
		if HRUlist is None:
			self.Table=None
		else:
			self.SetTable(HRUlist)
	
	def SetTable(self,HRUlist): 
		self.Table=list()
		self.TableSortedByRow=True
		for i in range(len(HRUlist)):
			row=list()
			for j in range(len(HRUlist[i])):
				c=HRUlist[i][j]
				dc=DataCell(c[0],c[1], c[1]/(c[0]+0.01) if c[0]==0 else c[1]/c[0], i, c[2],True)
				row.append( dc )
			self.Table.append(sorted(row,key=lambda x:x.ColNr))
		return self.Table
	
	def SortTableByColumn(self, CheckState=True):
		if CheckState and self.TableSortedByRow: 
			return self.Table
		self.TableSortedByRow=True
		for i in range(len(self.Table)):
			self.Table[i]=sorted(self.Table[i],key=lambda x:x.ColNr)
		return self.Table
	
	def Validate(self, distribution,ValidColumn=0):
		self.SortTableByColumn()
		validDistr=list()
		for rowNr in range(len(distribution)):
			colNr=distribution[rowNr]
			if (colNr<0)or(colNr>=len(self.Table[rowNr])):
				validDistr.append(ValidColumn)
			else:
				if self.Table[rowNr][colNr].isValid:
					validDistr.append(colNr)
				else:
					validDistr.append(ValidColumn)
		return validDistr
	
	def Calculate_CostNLoad(self, MeasureDistr):
		self.SortTableByColumn()
		TotalCost=TotalNLoad=0.0 
		for i in range(len(self.Table)):
			c=self.Table[i][MeasureDistr[i]]
			TotalCost += c.Cost
			TotalNLoad += c.dNLoad
		return (TotalCost,TotalNLoad)

	def Calculate_CostNLoadOverCost(self, MeasureDistr):
		self.SortTableByColumn()
		TotalCost=TotalNLoad=0.0 
		for i in range(len(self.Table)):
			c=self.Table[i][MeasureDistr[i]]
			TotalCost+=c.Cost
			TotalNLoad+=c.dNCLoad
		return (TotalCost,TotalNLoad)

	def FindMinMaxCostDistr(self):
		minCost,dNMinCost,dNCMinCost,minCostDistr = (0.0, 0.0, 0.0, [])
		maxCost,dNMaxCost,dNCMaxCost,maxCostDistr = (0.0, 0.0, 0.0, [])
		for row in self.Table:        
			it = min(row, key = lambda x:x.Cost)
			minCost += it.Cost
			dNMinCost += it.dNLoad
			dNCMinCost += it.dNCLoad
			minCostDistr.append(it.ColNr)
			it = max(row, key = lambda x:x.Cost)
			maxCost += it.Cost
			dNMaxCost += it.dNLoad
			dNCMaxCost += it.dNCLoad
			maxCostDistr.append(it.ColNr)
		return ((minCost, dNMinCost, dNCMinCost, minCostDistr), (maxCost, dNMaxCost, dNCMaxCost, maxCostDistr))

	def FindMinMaxPolutionReductionDistr(self):
		minCost,dNMinCost,dNCMinCost,minCostDistr = (0.0, 0.0, 0.0, [])
		maxCost,dNMaxCost,dNCMaxCost,maxCostDistr = (0.0, 0.0, 0.0, [])
		for row in self.Table:
			it = min(row, key = lambda x:x.dNLoad)
			minCost += it.Cost
			dNMinCost += it.dNLoad
			dNCMinCost += it.dNCLoad
			minCostDistr.append(it.ColNr)
			it = max(row, key = lambda x:x.dNLoad)
			maxCost += it.Cost
			dNMaxCost += it.dNLoad
			dNCMaxCost += it.dNCLoad
			maxCostDistr.append(it.ColNr)
		return ((minCost, dNMinCost, dNCMinCost, minCostDistr), (maxCost, dNMaxCost, dNCMaxCost, maxCostDistr))

	def MergeBlocks_dNLoad1(self,MaxBlockCount=100):
		bcount=len(self.Blocks)
		if bcount>MaxBlockCount:
			self.Blocks=sorted(self.Blocks,key=lambda x:x.dNLoadRange)
			cnt=float(bcount)/MaxBlockCount
			newBlocks=[]
			for i in range(MaxBlockCount):
				ML=[self.Blocks[j] for j in  range(int(i*cnt),min(int((i+1)*cnt),bcount))]
				rb=RowBlock()
				rb.dNLoadRange[0],rb.dNLoadRange[1]=ML[0].dNLoadRange[0],ML[-1].dNLoadRange[1]
				c=min(ML,key=lambda x:x.CostOptdN)
				rb.CostOptdN,rb.dNLoad,rb.OptdN=c.CostOptdN,c.dNLoad,c.OptdN
				c=max(ML,key=lambda x:x.dNCLoad)
				rb.CostOptdNC,rb.dNCLoad,rb.OptdNc=c.CostOptdNC,c.dNCLoad,c.OptdNc
				newBlocks.append(rb)
			self.Blocks=newBlocks
		return None
	def MergeBlocks1(self,MaxBlockCount=100):
		bcount=len(self.Blocks)
		if bcount>MaxBlockCount:
			self.Blocks=sorted(self.Blocks,key=lambda x:x.CostRange)
			cnt=float(bcount)/MaxBlockCount
			newBlocks=[]
			for i in range(MaxBlockCount):
				ML=[self.Blocks[j] for j in  range(int(i*cnt),min(int((i+1)*cnt),bcount))]
				rb=RowBlock()
				rb.dNLoadRange[0],rb.dNLoadRange[1]=ML[0].CostRange[0],ML[-1].CostRange[1]
				c=max(ML,key=lambda x:x.dNLoad)
				rb.CostOptdN,rb.dNLoad,rb.OptdN=c.CostOptdN,c.dNLoad,c.OptdN
				c=max(ML,key=lambda x:x.dNCLoad)
				rb.CostOptdNC,rb.dNCLoad,rb.OptdNc=c.CostOptdNC,c.dNCLoad,c.OptdNc
				newBlocks.append(rb)
			self.Blocks=newBlocks
		return None

	def MergeBlocks_dNLoad(self,MaxBlockCount=100):
		if len(self.Blocks)>MaxBlockCount:
			minC,maxC=min(self.Blocks,key=lambda x:x.dNLoadRange[0]).dNLoadRange[0], max(self.Blocks,key=lambda x:x.dNLoadRange[0]).dNLoadRange[0]
			#minC,maxC=min(self.Blocks,key=lambda x:x.dNLoad).dNLoad, max(self.Blocks,key=lambda x:x.dNLoad).dNLoad
			dc=(maxC-minC)/(MaxBlockCount-1)
			ML=[list() for i in range(MaxBlockCount)]
			newBlocks=[]
			for b in self.Blocks:
				nr = int( (b.dNLoadRange[0]-minC)/dc)
				#nr = int( (b.dNLoad-minC)/dc )
				ML[nr].append(b)
			for ml in ML:
				if len(ml)>0:
					rb=RowBlock()
					rb.dNLoadRange[0],rb.dNLoadRange[1]=min(ml,key=lambda x:x.dNLoadRange[0]).dNLoadRange[0], max(ml,key=lambda x:x.dNLoadRange[1]).dNLoadRange[1]
					c=min(ml,key=lambda x:x.CostOptdN)
					rb.CostOptdN,rb.dNLoad,rb.OptdN=c.CostOptdN,c.dNLoad,c.OptdN
					c=max(ml,key=lambda x:x.dNCLoad)
					rb.CostOptdNC,rb.dNCLoad,rb.OptdNc=c.CostOptdNC,c.dNCLoad,c.OptdNc
					newBlocks.append(rb)
			self.Blocks=newBlocks
		return None
	def AppendRow_dNLoad(self,RowData, MaxBlockCount=100):
		self.TableSortedByRow=False
		newBlocks=[]
		for b in self.Blocks:
			for dc in RowData:
				rb=RowBlock()
				rb.dNLoadRange[0],rb.dNLoadRange[1]=b.dNLoadRange[0]+dc.dNLoad,b.dNLoadRange[1]+dc.dNLoad
				rb.CostOptdN,rb.dNLoad=b.CostOptdN+dc.Cost,b.dNLoad+dc.dNLoad
				rb.OptdN=copy.copy(b.OptdN)
				rb.OptdN.append( dc.ColNr )                
				rb.CostOptdNC,rb.dNCLoad=b.CostOptdNC+dc.Cost,b.dNCLoad+dc.dNCLoad
				rb.OptdNc=copy.copy(b.OptdNc)
				rb.OptdNc.append( dc.ColNr )
				newBlocks.append(rb)
		self.Blocks=newBlocks
		self.MergeBlocks_dNLoad(MaxBlockCount)

	def MergeBlocks_P(self,MaxBlockCount=100):
		blen=len(self.Blocks)
		if blen>MaxBlockCount:
			self.Blocks=self.ParetoFrontObects(self.Blocks, lambda x:(x.CostOptdN,x.dNLoad), lambda x:x.dNLoad)
			blen=len(self.Blocks)
			if blen>MaxBlockCount:
				maxC,maxdN=self.Blocks[-1].CostOptdN-self.Blocks[0].CostOptdN,self.Blocks[-1].dNLoad-self.Blocks[0].dNLoad
				bld=dict( list(zip(list(range(blen-1)),[
					[ ( ( (self.Blocks[i].CostOptdN-self.Blocks[i+1].CostOptdN)**2 )*maxdN + 
						( (self.Blocks[i].dNLoad-self.Blocks[i+1].dNLoad)**2 )*maxC ) , self.Blocks[i],i ] 
							for i in range(blen-1) ] )) )
				del bld[0]
				while len(bld)>MaxBlockCount:
					mindist=min( list(bld.values()), key=lambda x:x[0])
					del bld[mindist[2]]
				self.Blocks=[self.Blocks[0]]+[i[1] for i in list(bld.values())]+[self.Blocks[-1]]
		return None
	def AppendRow_P(self,RowData, MaxBlockCount=100,Max_Cost=None):
		self.TableSortedByRow=False
		newBlocks=[]
		if len(self.Blocks)*len(RowData)<MaxBlockCount:
			prow=RowData
		else:
			prow=self.ParetoFrontObects(RowData, lambda x:(x.Cost,x.dNLoad),  lambda x:x.dNLoad)
		for b in self.Blocks:
			for dc in prow:
				mc=b.CostRange[0]+dc.Cost
				OptCost=b.CostOptdN+dc.Cost
				if (Max_Cost!=None) and ((mc>Max_Cost)or(OptCost>Max_Cost)):
					continue
				rb=RowBlock()
				rb.CostRange[0],rb.CostRange[1]=mc,b.CostRange[1]+dc.Cost
				rb.CostOptdN,rb.dNLoad=OptCost,b.dNLoad+dc.dNLoad
				rb.OptdN=copy.copy(b.OptdN)
				rb.OptdN.append( dc.ColNr )                
				rb.CostOptdNC,rb.dNCLoad =b.CostOptdNC+dc.Cost,b.dNCLoad+dc.dNCLoad
				rb.OptdNc=copy.copy(b.OptdNc); 
				rb.OptdNc.append( dc.ColNr )
				newBlocks.append(rb)
		self.Blocks=newBlocks
		self.MergeBlocks_P(MaxBlockCount)  

	def MergeBlocks(self,MaxBlockCount=100):
		if len(self.Blocks)>MaxBlockCount:
			minC,maxC=min(self.Blocks,key=lambda x:x.CostRange[0]).CostRange[0], max(self.Blocks,key=lambda x:x.CostRange[1]).CostRange[1]
			#minC,maxC=min(self.Blocks,key=lambda x:x.CostOptdN).CostOptdN, max(self.Blocks,key=lambda x:x.CostOptdN).CostOptdN
			dc=(maxC-minC)/(MaxBlockCount-1.0)
			ML=[list() for i in range(MaxBlockCount)]
			newBlocks=[]
			for b in self.Blocks:
				nr =  int( (b.CostRange[1]-minC)/dc)
				#nr =  int(math.floor( (b.CostOptdN-minC)/dc))
				ML[nr].append(b)
			for ml in ML:
				if len(ml)>0:
					rb=RowBlock()
					rb.CostRange[0],rb.CostRange[1] = min(ml,key=lambda x:x.CostRange[0]).CostRange[0], max(ml,key=lambda x:x.CostRange[1]).CostRange[1]
					c=max(ml,key=lambda x:x.dNLoad)
					rb.CostOptdN,rb.dNLoad,rb.OptdN=c.CostOptdN,c.dNLoad,c.OptdN
					c=max(ml,key=lambda x:x.dNCLoad)
					rb.CostOptdNC,rb.dNCLoad,rb.OptdNc=c.CostOptdNC,c.dNCLoad,c.OptdNc
					newBlocks.append(rb)
			self.Blocks=newBlocks
		return None

	def AppendRow(self,RowData, MaxBlockCount=100,Max_Cost=None):
		self.TableSortedByRow=False
		newBlocks=[]
		for b in self.Blocks:
			for dc in RowData:
				mc=b.CostRange[0]+dc.Cost
				OptCost=b.CostOptdN+dc.Cost
				if (Max_Cost!=None) and ((mc>Max_Cost)or(OptCost>Max_Cost)):
					continue
				rb=RowBlock()
				rb.CostRange[0],rb.CostRange[1]=mc,b.CostRange[1]+dc.Cost
				rb.CostOptdN,rb.dNLoad=OptCost,b.dNLoad+dc.dNLoad
				rb.OptdN=copy.copy(b.OptdN)
				rb.OptdN.append( dc.ColNr )                
				rb.CostOptdNC,rb.dNCLoad =b.CostOptdNC+dc.Cost,b.dNCLoad+dc.dNCLoad
				rb.OptdNc=copy.copy(b.OptdNc); 
				rb.OptdNc.append( dc.ColNr )
				newBlocks.append(rb)
		self.Blocks=newBlocks
		self.MergeBlocks(MaxBlockCount)
	def writetxt(self,filename):
		with open(filename,"w") as f:
			f.write("Cost\tLR\tCost1\tCLR\n")
			for b in self.Blocks:
				f.write("{0}\t{1}\t{2}\t{3}\n".format(b.CostOptdN,b.dNLoad,b.CostOptdNC, b.dNCLoad))

	def PrintAll(self):
		for b in self.Blocks:
			print(("CostRange ( {0}, {1} )".format(b.CostRange[0],b.CostRange[1])))     
			print(("Cost={0}, dNLoad={1},optPath={2} )".format(b.Cost,b.dNLoad,b.OptdN)))
	def ParetoFrontObects(self,ListOfObjects, GetCostdNFunction,GetdNFunction):
		olist=sorted(ListOfObjects,key=GetCostdNFunction)
		olist=list(enumerate(olist))
		PFRONT=list()
		prev=0
		for b in olist:
			cur=b[0]
			count=0
			b_dNLoad=GetdNFunction(b[1])
			for j in range(prev,cur):
				if b_dNLoad<GetdNFunction(olist[j][1]):
					count+=1
			if count==0:
				PFRONT.append(b[1])
				prev=cur
		return PFRONT
	
	def SelectParetoFrontBlocks(self):
		self.Blocks=sorted(self.Blocks,key=lambda x:(x.CostOptdN,x.dNLoad))
		PFRONT=list()
		i=0
		for b in self.Blocks:
			b.SortedNr=i
			i+=1
		prev=0
		for b in self.Blocks:
			cur=b.SortedNr
			count=0
			for j in range(prev,cur):
				if b.dNLoad<self.Blocks[j].dNLoad:
					count+=1
			if count==0:
				PFRONT.append(b)
				prev=cur
		self.Blocks=PFRONT
	
	def CalcGuessParetoCurve1(self,HRUlist,IntervalCount=200):
		if HRUlist is not None:
			self.SetTable(HRUlist)
		mmcd=self.FindMinMaxCostDistr()
		me=self.FindMaximumPolutionReductionDistr()
		#minCost=mmcd[0][0]
		maxCost=me[0][0]
		me,mmcd=None,None
		for i in range(IntervalCount):
			self.Blocks=[RowBlock()]
			border=maxCost/IntervalCount*(i+1.0)
			for r in self.Table:
				self.AppendRow(r,100,maxCost/IntervalCount*(i+1.0))
			bloksInRange1=[b for b in self.Blocks if (b.CostOptdN<=border) ]
			b=max(bloksInRange1,key=lambda x:x.dNLoad)
			print(("Pareto curve {0}\t{1}  {2}".format(b.CostOptdN,b.dNLoad,self.Calculate_CostNLoad(b.OptdN))))

	def AddMinMaxPoints(self):
		iaCost = self.FindMinMaxCostDistr()
		rb = RowBlock()
		rb.OptdN = iaCost[0][3]
		rb.CostOptdN = iaCost[0][0]
		rb.dNLoad = iaCost[0][1]
		self.Blocks.append(rb)
		iaLoad = self.FindMinMaxPolutionReductionDistr()
		rb = RowBlock()
		rb.OptdN = iaLoad[1][3]
		rb.CostOptdN = iaLoad[1][0]
		rb.dNLoad = iaLoad[1][1]
		self.Blocks.append(rb)

	def CalcRandomGuessParetoCurve(self,count = 100):
		self.Blocks=[]
		self.AddMinMaxPoints()
		import random
		for i in range(2,count):
			rb = RowBlock()
			rb.OptdN = []
			for rnr in range(len(self.Table)):
				rb.OptdN.append(random.randint(0,len(self.Table[rnr])-1))
			rb.CostOptdN, rb.dNLoad = self.Calculate_CostNLoad(rb.OptdN)
			self.Blocks.append(rb)

	def CalcGuessParetoCurve(self,HRUlist=None,IntervalCount=[200,200,2500], methodNr=2):
		outputFreq=25 # %
		if HRUlist is not None:
			self.SetTable(HRUlist)
		mmcd=self.FindMinMaxCostDistr()
		me=self.FindMinMaxPolutionReductionDistr()
		maxCost=me[1][0]
		me,mmcd=None,None    
		bloksInRange1,bloksInRange2,bloksInRange3=[],[],[]  
		if type(IntervalCount)==type(1):
			intervalCount=[IntervalCount,IntervalCount,IntervalCount]
		else:
			intervalCount=IntervalCount
		ii=1
		tl=len(self.Table)*outputFreq
		if (methodNr==0)or(methodNr<0):
			print(("Precondition method a, point count {0}".format(intervalCount[0])))
			self.Blocks=[RowBlock()]
			for r in self.Table:
				self.AppendRow(r,intervalCount[0],maxCost)
				v,p=divmod(ii*100,tl)
				if p==0:
					print(("progress: {0}%".format(v*outputFreq)))
				ii+=1
			bloksInRange1=[b for b in self.Blocks if (b.CostOptdN<=maxCost) ] 
		ii=1
		if (methodNr==1)or(methodNr<0):
			print(("Precondition method b, point count {0}".format(intervalCount[1])))
			self.Blocks=[RowBlock()]
			for r in self.Table:
				self.AppendRow_dNLoad(r,intervalCount[1])
				v,p=divmod(ii*100,tl)
				if p==0:
					print(("progress: {0}%".format(v*outputFreq)))
				ii+=1
			bloksInRange2=[b for b in self.Blocks if (b.CostOptdN<=maxCost) ] 
		ii=1    
		if (methodNr==2)or(methodNr<0):
			print(("Precondition method c, point count {0}".format(intervalCount[2])))
			self.Blocks=[RowBlock()]
			for r in self.Table:
				self.AppendRow_P(r,intervalCount[2])
				v,p=divmod(ii*100,tl)
				if p==0:
					print(("progress: {0}%".format(v*outputFreq)))
				ii+=1
			bloksInRange3=[b for b in self.Blocks if (b.CostOptdN<=maxCost) ]
		self.Blocks=bloksInRange1+bloksInRange2 + bloksInRange3
		self.AddMinMaxPoints()
		self.SelectParetoFrontBlocks()
	
	def Save(self,FileName):            
		SavePyObject(pythonObject=(self.Blocks,self.TableSortedByRow,self.Table),FileName=FileName)       
	def Load(self,FileName):
		self.Blocks,self.TableSortedByRow,self.Table=LoadPyObject(FileName)


#============================================================================================================        
class ParetoFrontRecord():
	def __init__(self,fitness,distr):
		self.fitness,self.distr,sortedNr= fitness,distr,0
#============================================================================================================
class GAParetoCurveSettings():
	def __init__(self,OptionDict={}):
		self.PreconditionMaxMergeCount=[200,200,2500]
		self.PreconditionMethodNr=-1
		self.PreconditionType="Estimate" #"RandomU", "RandomNU", "Estimate "
		self.offspringCount = 300
		self.mutpb=0.5
		self.cxpb=1.0-self.mutpb
		self.indpb=0.1
		self.ParetoPointCount=100
		self.SelectionFunction="NSGA2"
		self.maxGenerationCount=100
		self.OptimisationTolerance=1E-6        
		self.ToleranceMeasurmentStep=10
		self.UpdateSettings(OptionDict)
	def SettingsToDict(self):
		return self.__dict__
	def UpdateSettings(self,SettingsDict):
		for k in list(self.__dict__.keys()):
			v=SettingsDict.get(k)
			if v!=None:
				self.__dict__[k]=v
		for k,v in list(SettingsDict.items()):
			if self.__dict__.get(k) is None:
				self.__dict__.update({k:v})

#---------------------------------------------------------------------------------------------
def CalcMinMaxCostDistr(CostNLoadredList):
	"""    
	- MeasureCostNLoadTable:
	CostNLoadredList -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]      
	return ( (minCost,dNMinCost,minCostDistr),(MaxCost,dNMaxCost,MaxCostDistr) )
	"""
	minCost,dNMinCost,minCostDistr = (0.0, 0.0, [])
	maxCost,dNMaxCost,maxCostDistr = (0.0, 0.0, [])
	for i in range(len(CostNLoadredList)):        
		it = min(CostNLoadredList[i],key = lambda x:x[0])
		minCost += it[0]
		dNMinCost += it[1]
		minCostDistr.append(it[2])
		it = max(CostNLoadredList[i],key = lambda x:x[0])
		maxCost += it[0]
		dNMaxCost += it[1]
		maxCostDistr.append(it[2])
	return ((minCost, dNMinCost, minCostDistr), (maxCost, dNMaxCost, maxCostDistr))
#---------------------------------------------------------------------------------------------
def CalcMinMaxPolutionReductionDistr(CostNLoadredList):
	"""Procedure    
	-CostNLoadredList -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]  	
	"""
	mindNC, mindN, mindNDistr = (0.0, 0.0, [])
	maxdNC, maxdN, maxdNDistr = (0.0, 0.0, [])
	for i in range(len(CostNLoadredList)):        
		it = min(CostNLoadredList[i],key = lambda x:x[1])
		mindNC += it[0]
		mindN += it[1]
		mindNDistr.append(it[2])		
		it = max(CostNLoadredList[i],key = lambda x:x[1])
		maxdNC += it[0]
		maxdN += it[1]
		maxdNDistr.append(it[2])
	return ((mindNC, mindN, mindNDistr),(maxdNC, maxdN, maxdNDistr))
#---------------------------------------------------------------------------------------------
def CalcCostNLoadreduction(CostNLoadredList, MeasureDistr, isSorted=True):
	""" Procedure calcilate total cost and nitrogen load difference for the applied measures(MeasureDistr)
	CostNLoadredList -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]  	
	MeasureDistr list
	returns (total cost, total nitrogen load difference)
	"""
	TotalCost = 0.0
	TotalNLoad = 0.0 
	for i in range(len(CostNLoadredList)): 
		if not isSorted:
			CostNLoadredList[i] = sorted(CostNLoadredList[i],key = lambda x:x[2])
		row = CostNLoadredList[i]
		it = row[MeasureDistr[i]]
		TotalCost += it[0]
		TotalNLoad += it[1]
	return (TotalCost,TotalNLoad)
#---------------------------------------------------------------------------------------------
def GetMeasureIDDistr(CostNLoadredList,MeasureDistr,isSorted=True):
	""" Procedure calcilate total cost and nitrogen load difference for the applied measures(MeasureDistr)
	CostNLoadredList -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]  	
	MeasureDistr list
	returns []
	"""
	res=[]
	for i in range(len(CostNLoadredList)): 
		if not isSorted:
			CostNLoadredList[i] = sorted(CostNLoadredList[i],key = lambda x:x[2])
		row = CostNLoadredList[i]
		it = row[MeasureDistr[i]]
		res.append(it[3])
	return res
#---------------------------------------------------------------------------------------------
class GeneticCalcParetoCurve(ParetoCurve):
	from deap import tools
	from deap import algorithms
	from deap import base, creator
	def __init__(self,HRUmap,HRUlist,GASettings):
		"""
		HRUmap,HRUlist = CalcHistory.WatershedCalcHistory.PrepareCostLoadTable()

		HRUmap ->  {Nr in HRUlist: HRU id] )}

					 measure id1 Nr0, measure id		  measure id2 Nr1, measure id
					      v                      v
		HRUlist -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]
		"""
		self.HRUmap = HRUmap
		self.HRUlist = HRUlist
		ParetoCurve.__init__(self, HRUlist)
		self.GASettings = GASettings
		self.GASettings.offspringCount = max(len(HRUlist),self.GASettings.offspringCount)
		self.up = [len(HRUlist[i])-1 for i in range(len(HRUlist))]
		#min max polution reduction
		self.minmaxLoadR = self.FindMinMaxPolutionReductionDistr()
		#min max cost
		self.minmaxCost = self.FindMinMaxCostDistr()
		self.DeltaCost = self.minmaxLoadR[1][0] - self.minmaxCost[0][0]
		self.DeltaLoadR = self.minmaxLoadR[1][1] - self.minmaxCost[0][1] 
		self.costInterval=self.DeltaCost/self.GASettings.ParetoPointCount
		self.toolbox = self.base.Toolbox()
		self.creator.create("FitnessMin", self.base.Fitness, weights=(-1.0,1.0))# cost, NLoadReduction
		self.creator.create("Individual", list, fitness=self.creator.FitnessMin)        
		self.toolbox.register("attribute", self.SetAttributeRandom )
		self.toolbox.register("individual",self.CreateNewIndividual, self.creator.Individual )
		#self.toolbox.register("attribute", self.SetRandomAttribute )
		#self.toolbox.register("individual", self.tools.initRepeat, self.creator.Individual, self.toolbox.attribute, n=len(self.HRUlist))
		self.toolbox.register("population", self.tools.initRepeat, list, self.toolbox.individual,n=self.GASettings.offspringCount)
		self.toolbox.register("individual_guess", self.initIndividual, self.creator.Individual)
		self.toolbox.register("population_guess", self.initPopulation, list, self.toolbox.individual_guess, self)
		self.toolbox.register("mate", self.tools.cxTwoPoint)
		self.toolbox.register("mutate", self.tools.mutUniformInt,low=0, up=self.up, indpb=self.GASettings.indpb)
		self.toolbox.register("evaluate", self.evaluate)
		if self.GASettings.SelectionFunction=="NSGA2":
			self.toolbox.register("select", self.tools.selNSGA2)
		else:
			self.toolbox.register("select", self.tools.selSPEA2)
		#self.offspringCount=300
		#self.mutpb=0.5
		#self.cxpb=1.0-self.mutpb
		#self.indpb=0.1
		#self.ParetoPointCount=100
		#self.SelectionFunction="NSGA2"
		#self.maxGenerationCount=100
		#self.OprimisationTolerance=1E-6        

		#self.ToleranceMeasurmentStep=10		
		self.offspring=None
		self.population=None
		self.attributeMaxVal=0
		self.MinMaxCost=None
		self.ParetoFront=list()		
		self.minCost=None       
		self.FrontAreas=list()
		self.ParetoFront=list() # [ParetoFrontRecord1,ParetoFrontRecord2,..]
		self.OptimisationInfo=""
		self.InitGA()

	def InitGA(self):
		#self.minCost=self.MinMaxCost[0][0]
		#me=self.FindMaximumPolutionReductionDistr()
		#cnc=self.Calculate_CostNLoadOverCost(me[0][2])
		#self.MinMaxCost=(self.MinMaxCost[0], (me[0][0],me[0][1],cnc[1],me[0][2]))
		#self.costInterval=(self.MinMaxCost[1][0]-self.minCost)/self.ParetoPointCount
		self.FirstGeneration()
		self.UpdateParetoFront(self.population, addToDistanceList=False)

	def SetAttributeRandom(self, AttributeNr):
		return random.randint(0,self.up[AttributeNr])

	def CreateNewIndividual(self,container):
		 return container( self.SetAttributeRandom(i) for i in range(self.HRUlist) ) 

	def SelectParetoFront(self):
		self.ParetoFront=sorted(self.ParetoFront,key=lambda x:x.fitness)
		PFRONT=list()
		i=0
		for b in self.ParetoFront:
			b.sortedNr=i
			i+=1
		prev=0
		for b in self.ParetoFront:
			cur=b.sortedNr
			count=0
			for j in range(prev,cur):
				if b.fitness[1]<self.ParetoFront[j].fitness[1]:
					count+=1
			if count==0:
				PFRONT.append(b)
				prev=cur
		self.ParetoFront=PFRONT
	def GetFrontInterval(self, cost):
		res=int( (cost-self.minCost)/self.costInterval)
		if (res<0)or(res>=len(self.ParetoFront)):
			res=None
		return res
	def evaluate(self,individual):
		return self.Calculate_CostNLoad(individual)
	#def SetRandomAttribute(self):
	#	return random.randint(0,self.attributeMaxVal)
	def initIndividual(self,icls, content):
		return icls(content)
	def initPopulation(self,pcls, ind_init, Row_Blocks):
		zz=[ind_init([it for it in c.OptdN]) for c in self.Blocks] 
		return pcls( z for z in zz )
	def FirstGeneration(self):
		if self.GASettings.PreconditionType == "Estimate":
			self.CalcGuessParetoCurve(None, self.GASettings.PreconditionMaxMergeCount,self.GASettings.PreconditionMethodNr)
		else: # self.GASettings.PreconditionType == RandomU:
			self.CalcRandomGuessParetoCurve(self.GASettings.offspringCount)
		if len(self.Blocks)>1:
			self.population = self.toolbox.population_guess()
		else:
			self.population=self.toolbox.population()    
		self.SetFittnes(self.population)
	def ParetoFrontAsTable(self):
		ParetoFrontTable=tableofcolumn.TTable()
		cl=ParetoFrontTable.addColumn(datatype=type(1.1),name="Cost",unit="",Sample=None)  
		cl.Data=[pfi.fitness[0] for pfi in self.ParetoFront]
		cl=ParetoFrontTable.addColumn(datatype=type(1.1),name="Polution reduction",unit="",Sample=None)
		cl.Data=[pfi.fitness[1] for pfi in self.ParetoFront]
		for m in range(len(self.Table)):
			cl=ParetoFrontTable.addColumn(datatype=type(1),name="HRU {0}".format(m),unit="-",Sample=None)
			cl.Data=[pfi.distr[m] for pfi in self.ParetoFront]
		return ParetoFrontTable
	def FrontAreasAsTable(self):
		fa=tableofcolumn.TTable()
		c0=fa.addColumn(datatype=type(1),name="iteration Nr.",unit="",Sample=None) 
		c1=fa.addColumn(datatype=type(1.1),name="dist",unit="",Sample=None)  
		for i in range(len(self.FrontAreas)):
			c0.Data.append(i+1)
			c1.Data.append(self.FrontAreas[i])
		return fa 
	def Area(self):
		a=0.0
		self.ParetoFront=sorted(self.ParetoFront,key=lambda x:x.fitness)
		MaxArea=(self.ParetoFront[-1].fitness[0]-self.ParetoFront[0].fitness[0])*(self.ParetoFront[-1].fitness[1]-self.ParetoFront[0].fitness[1])
		if MaxArea>0:
			for i in range(len(self.ParetoFront)-1):
				a+=(self.ParetoFront[i+1].fitness[1]+self.ParetoFront[i].fitness[1])*(self.ParetoFront[i+1].fitness[0]-self.ParetoFront[i].fitness[0])
			return 0.5*a/MaxArea
		else:
			return 0.0
	def UpdateParetoFront(self,IndividualList,addToDistanceList=True):
		self.ParetoFront=sorted(self.ParetoFront,key=lambda x:x.fitness)       
		distance=0.0
		for ind in IndividualList:
			pfi=ParetoFrontRecord(ind.fitness.values,self.Validate([i for i in ind]))
			distExists=False
			for pfii in self.ParetoFront:
				if pfi.distr==pfii.distr:
					distExists=True
					break
			if not distExists:
				self.ParetoFront.append(pfi)
		self.SelectParetoFront()
		distance=self.Area()
		if addToDistanceList:
			self.FrontAreas.append(distance)
		return distance
	def NewGeneration(self):
		self.offspring = self.algorithms.varOr(self.population, self.toolbox,
										 lambda_=self.GASettings.offspringCount,
										 cxpb=self.GASettings.cxpb,
										 mutpb=self.GASettings.mutpb)        
		self.SetFittnes(self.offspring)
		self.population=self.toolbox.select(self.offspring+self.population,k=self.GASettings.offspringCount)
		self.UpdateParetoFront(self.population)
	def SetFittnes(self,individualList):
		fitnesses=self.toolbox.map(self.toolbox.evaluate,individualList)
		for ind, fit in zip(individualList, fitnesses):
			ind.fitness.values = fit
	def ReduceParetoFront(self):
		if self.GASettings.ParetoPointCount<len(self.ParetoFront):
			import math		
			dcost = self.ParetoFront[-1].fitness[0]-self.ParetoFront[0].fitness[0]
			dloadR = self.ParetoFront[-1].fitness[1]-self.ParetoFront[0].fitness[1]
			l=0.0
			length=[]
			length.append( l )
			for i in range(1,len(self.ParetoFront)):
				dc=(self.ParetoFront[i].fitness[0]-self.ParetoFront[i-1].fitness[0])/dcost
				dr=(self.ParetoFront[i].fitness[1]-self.ParetoFront[i-1].fitness[1])/dloadR
				dl = math.sqrt( dc*dc+dr*dr )
				l +=dl
				length.append( l )
			icount=self.GASettings.ParetoPointCount-1
			dl = l/icount
			hist=[[] for i in  range(icount+5)]
			for i in range(1,len(self.ParetoFront)):
				Nr = int(length[i]/dl)
				hist[Nr].append(self.ParetoFront[i])
			res = []
			res.append(self.ParetoFront[0])
			for i in range(len(hist)):
				if len(hist[i])>0:
					res.append(hist[i][-1])
			self.ParetoFront = res
	def EvaluateParetoFront(self):
		tolerance=1E10
		EpochCount=0
		while (tolerance>self.GASettings.OptimisationTolerance)and(EpochCount<self.GASettings.maxGenerationCount):
			self.NewGeneration()
			if len(self.FrontAreas)>self.GASettings.ToleranceMeasurmentStep:
				tolerance=(self.FrontAreas[-1]-self.FrontAreas[-self.GASettings.ToleranceMeasurmentStep])/self.GASettings.ToleranceMeasurmentStep
			if (EpochCount)%self.GASettings.ToleranceMeasurmentStep == 0:
				print(("Epoch {0}, tolerance {1}".format(EpochCount+1,tolerance)))
			EpochCount+=1
		if tolerance<=self.GASettings.OptimisationTolerance:
			self.OptimisationInfo="Converged in {0} iterations, tolerance {1}".format(EpochCount,tolerance)
		else:
			self.OptimisationInfo="Not converged in {0} iterations, tolerance {1}".format(EpochCount,tolerance)
	def GetHRUMeasuresDict(self):
		res=[]
		for i in range(len(self.ParetoFront)):
			HRUM = {}
			for j in range(len(self.ParetoFront[i].distr)):
				Nr=self.ParetoFront[i].distr[j]
				HRUM.update( {self.HRUmap[j]: self.HRUlist[j][Nr][3]} )
			#											NNo3Conc,calcuuid, isBabdWaterQuality
			res.append([HRUM,self.ParetoFront[i].fitness,None, None, None])
		return res
	def SaveParetoFront(self,filename):
		with open(filename,"w") as f:
			f.write("Cost,load reduction, measure ID, measure ID ...\n")
			f.write("cost\tload reduction")
			for i in range(len(self.HRUlist)):
				f.write("\tHRU{0}".format(self.HRUmap[i]))
			f.write("\n")
			for i in range(len(self.ParetoFront)):
				f.write("{0}\t{1}".format(self.ParetoFront[i].fitness[0],self.ParetoFront[i].fitness[1]))
				for j in range(len(self.ParetoFront[i].distr)):
					nr=self.ParetoFront[i].distr[j]
					id=self.HRUlist[j][nr][3]
					f.write("\t{0}".format( id ))
				f.write("\n")