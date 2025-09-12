# -*- coding: utf-8 -*-
import os, shutil, uuid, datetime, configparser
import zipfile
import config, settings
import tableofcolumn
import catchments
import result_processing
import ApplyMeasures

def GetNO3LoadbyHRU(watershed):
	# kg/ha
	hruidNO3 = result_processing.prepare_hru_loads(project=watershed.project,
												   watershednamelist=[watershed.ProjectName()],
												   txtFileName="",
												   featureClass="",
												   callbacks=[("NO3", lambda a: a[6] + a[7] + a[8] + a[9])],
												   returnloads=True, yearly=True)
	return hruidNO3


def GetdNNO3Conc(watershed):
	startdate = datetime.datetime(1997, 1, 1)  # None
	enddate = datetime.datetime(2013, 1, 1)  # None
	model_output_substances = ["NO3"]
	model_reach_callback = [lambda a: a[17] / a[6] * 1e3 / 86400.0 if a[6] > 0.0 else None]
	model_reach_pars = list(zip(model_output_substances, model_reach_callback))
	model_res_callback = [lambda a: a[19] / a[5] * 1e3 / 86400.0 if a[5] > 0.0 else None]
	model_res_pars = list(zip(model_output_substances, model_res_callback))
	idConc = result_processing.prepare_reach_concentrations(project=watershed.project,
															watershednamelist=[watershed.ProjectName()],
															callbacks_rch=model_reach_pars,
															callbacks_rsv=model_res_pars,
															startdate=startdate, enddate=enddate,
															rch_rsv_separately=False, yearly=False)
	NNO3 = 0.0
	N = 0
	for i in idConc.values():
		if i is not None:
			ii = i.get("NO3")
			if ii is not None:
				N += 1
				NNO3 += ii
	if N > 0:
		NNO3 = NNO3 / N
	return NNO3

import collections
HistoryVarDecript = collections.namedtuple('HistoryVarDecript', 'PythonType Name Units DBType GetFromHistoryF')

historyHRUVars=(HistoryVarDecript(type(1),"HRU","","LONG",None),							#0
				HistoryVarDecript(type(1), "Measure", "","LONG",None),						#1
				HistoryVarDecript(type(1.1), "Area", "ha","DOUBLE",None),					#2
				HistoryVarDecript(type(1.1), "Cost", "Euro/ha/year","DOUBLE",None),				#3
				HistoryVarDecript(type(1.1), "NO3Load", "kg [NO3]/ha/year","DOUBLE",None),		#4
				HistoryVarDecript(type(1.1), "NO3Reduction", "kg [NO3]/ha/year","DOUBLE",None),	#5
				HistoryVarDecript(type(1), "Applicable", "","SHORT",None) )					#6

historyWatershedVars=(
				HistoryVarDecript(type(""),"CalcID","","TEXT", lambda x:str(x.CurrentRecord.CalcUUID)),									#0
				HistoryVarDecript(type(""),"Status","","TEXT", lambda x:str(x.Summary.CurrentStatus)),									#1
				HistoryVarDecript(type(1),"isBest","","SHORT", lambda x:int(x.Summary.BestCalc==x.CurrentRecord.CalcUUID)),				#2
				HistoryVarDecript(type(1),"WatershedID","","LONG", lambda x:x.WatershedFolders.watershed.id),							#3
				HistoryVarDecript(type(1),"CalcType","","LONG", lambda x:x.CurrentRecord.CalcType),										#4
				HistoryVarDecript(type(1.1), "Area", "m^2","DOUBLE", lambda x:x.CurrentRecord.WatershedHRUtable.TotalArea),				#5
				HistoryVarDecript(type(1.1), "Cost", "Euro/year","DOUBLE", lambda x:x.CurrentRecord.WatershedHRUtable.TotalCost),			#6
				HistoryVarDecript(type(1.1), "NO3Load", "kg [NO3]/year","DOUBLE", lambda x:x.CurrentRecord.WatershedHRUtable.TotalLoad),		#7
				HistoryVarDecript(type(1.1), "NO3Reduction", "kg [NO3]/year","DOUBLE", lambda x:x.CurrentRecord.WatershedHRUtable.TotalLoadReduction), #8 
				HistoryVarDecript(type(1), "NO3conc", "mg/l","DOUBLE", lambda x:x.CurrentRecord.NNO3) )								#9

Meter2Toha=1.0E-4
haToMeter2=1.0E4

class WatershedHRUtable(tableofcolumn.TTable):
	def __init__(self, watershed, fileName=None):
		tableofcolumn.TTable.__init__(self)
		self.ColumnDescription = historyHRUVars
		self.watershed = watershed
		self.TotalArea = 0.0
		self.TotalCost = 0.0
		self.TotalLoad = 0.0
		self.TotalLoadReduction = 0.0
		if fileName is None:
			for d in self.ColumnDescription:
				self.addColumn(d[0], d[1], d[2])
			self.InitTable()
		else:
			self.Load(fileName)

	def InitTable(self):
		self.TotalLoad = 0.0
		self.TotalLoadReduction = 0.0
		for c in self.Columns:
			c.Data = []
		for cment in self.watershed.catchments:
			for hru in cment.HRUs:
				self.Columns[0].Data.append(hru.id)
				self.Columns[1].Data.append(0)
				self.Columns[2].Data.append(hru.area / cment.totHRUArea * cment.area * Meter2Toha) 
				self.Columns[3].Data.append(0.0)
				self.Columns[4].Data.append(0.0)
				self.Columns[5].Data.append(0.0)
				self.Columns[6].Data.append(1)
		self.sortByCol(self.Columns[0])
		self.UpdateRowIndex()
		self.TotalArea = self.CalcTotalVal("Area")

	def UpdateArea(self):
		self.UpdateRowIndex()
		data=self.getCol("Area").Data
		for cment in self.watershed.catchments:
			for hru in cment.HRUs:
				Nr=self.RowIndex.get(hru.id)
				if Nr is not None:
					data[Nr]=hru.area / cment.totHRUArea * cment.area * Meter2Toha
		self.TotalArea = self.CalcTotalVal("Area")

	def Load(self, FileName=None, StrBuffer=None):
		if (FileName is None) and (StrBuffer is not None):
			self.loadFromStringBuffer(StrBuffer, delimeter="\t", readHeader=True, readUnits=True)
		else:
			self.loadFromFile(FileName, delimeter="\t", readHeader=True, readUnits=True)
		for i in range(0, len(self.ColumnDescription)):
			self.Columns[i].changeDataType(self.ColumnDescription[i][0])
		self.sortByCol(self.Columns[0])
		self.UpdateRowIndex()
		self.CalcTotalVals()

	def SetMeasureForAllHRU(self, MeasureNr):
		M = self.getCol("Measure").Data
		for i in range(len(M)):
			M[i] = MeasureNr
		self.UpdateCost()

	def UpdateCost(self):
		"""
		ApplayMeasures.measures is ApplayMeasures.Measures object
		"""
		tableHRUIDCol = self.Columns[0].Data
		tableCostCol = self.getCol("Cost").Data
		tableMsrCol = self.getCol("Measure").Data
		tableAreaCol = self.getCol("Area").Data
		tableApplCol = self.getCol("Applicable").Data
		msrsDict = dict([(m.ID, m) for m in ApplyMeasures.SelectedMeasures])
		for i in range(len(tableHRUIDCol)):
			m = msrsDict.get(tableMsrCol[i])
			if (m is None)and(tableApplCol[i]!=1):
				tableCostCol[i] = 0.0
			else:
				hruid = tableHRUIDCol[i]
				tableCostCol[i] = m.getCost(hruid) / Meter2Toha
		self.TotalCost = self.CalcTotalVal("Cost")

	def CalcNO3Load(self):
		hruidNO3 = GetNO3LoadbyHRU(self.watershed)
		tableHRUIDCol = self.Columns[0].Data
		tableNO3Col = self.getCol("NO3Load").Data
		for i in range(len(tableHRUIDCol)):
			hruid = tableHRUIDCol[i]
			subsVal = hruidNO3.get(hruid)
			if subsVal is None:
				tableNO3Col[i] = None
			else:
				val = subsVal.get("NO3")
				if val is None:
					tableNO3Col[i] = None
				else:
					tableNO3Col[i] = val
		self.TotalLoad = self.CalcTotalVal("NO3Load")

	def CalcLoadReduction(self, BaseLineWatershedHRUtable):
		tableHRUIDCol = self.getCol("HRU").Data
		tableNO3Load = self.getCol("NO3Load").Data
		tableNO3Red = self.getCol("NO3Reduction").Data
		#tableApplCol = self.getCol("Applicable").Data
		BaseLineWatershedHRUtable.RowIndex = dict(
			list(zip(BaseLineWatershedHRUtable.getCol("HRU").Data, BaseLineWatershedHRUtable.getCol("NO3Load").Data)))
		for i in range(len(tableHRUIDCol)):
			val = BaseLineWatershedHRUtable.RowIndex.get(tableHRUIDCol[i])
			val0 = tableNO3Load[i]
			if (val is None) or (val0 is None):
				tableNO3Red[i] = None
			else:
				tableNO3Red[i] = val - val0
		self.TotalLoadReduction = self.CalcTotalVal("NO3Reduction")

	def CalcTotalVal(self, colNrorName):
		v = 0.0		
		tableApplCol = self.getCol("Applicable").Data
		tableAreaCol = self.getCol("Area").Data
		data = self.getCol(colNrorName).Data
		if colNrorName in [historyHRUVars[i].Name for i in [3,5]]+[3,5]:
			for i in range(len(data)):
				if tableApplCol[i]==1:
					v += data[i] * tableAreaCol[i]
		elif colNrorName in [historyHRUVars[i].Name for i in [4]]+[4]:
			for i in range(len(data)):
				v += data[i] * tableAreaCol[i]
		elif colNrorName in [historyHRUVars[2].Name, 2]:
			for i in range(len(data)):
				if tableApplCol[i]==1:
					v += data[i] 
			v = v * haToMeter2
		else:			
			for L in data:
				v += L
		return v
		
	def CalcTotalVals(self):
		"""
		Calculate total cost, total load and total load reduction 
		"""
		self.TotalArea = self.CalcTotalVal("Area")
		self.TotalCost = self.CalcTotalVal("Cost")
		self.TotalLoad = self.CalcTotalVal("NO3Load")
		self.TotalLoadReduction = self.CalcTotalVal("NO3Reduction")

	def Save(self, FileName):
		self.sortByCol(self.Columns[0])
		self.saveToFile(FileName, writeHeader=True, writeUnits=True)

	def isEqual(self, aWatershedHRUtable):
		if self.RowCount != aWatershedHRUtable.RowCount:
			return False
		self.sortByCol(self.Columns[0])
		aWatershedHRUtable.sortByCol(aWatershedHRUtable.Columns[0])
		return (self.Columns[0].Data == aWatershedHRUtable.Columns[0].Data) and (self.Columns[1].Data == aWatershedHRUtable.Columns[1].Data)

	def UpdateRowIndex(self):
		self.RowIndex = dict(list(zip(self.Columns[0].Data, list(range(len(self.Columns[0].Data))))))

class UpstreamWatershedsTable(tableofcolumn.TTable):
	def __init__(self, watershed, fileName=None):
		tableofcolumn.TTable.__init__(self)
		self.ColumnDescription = [(type(""), "Project name", ""), (type(""), "calc.uuid", "")]
		self.watershed = watershed
		if fileName is None:
			for d in self.ColumnDescription:
				self.addColumn(d[0], d[1], d[2])
			for wsh in watershed.Predecessors:
				self.Columns[0].Data.append(wsh.ProjectName())
				self.Columns[1].Data.append(str(wsh.CalcHistory.Summary.BestCalc))
			self.sortByCol(self.Columns[0])
			self.UpdateRowIndex()
		else:
			self.Load(fileName)

	def Load(self, FileName=None, StrBuffer=None):
		if (FileName is None) and (StrBuffer is not None):
			self.loadFromStringBuffer(StrBuffer, delimeter="\t", readHeader=True, readUnits=False)
		else:
			self.loadFromFile(FileName, delimeter="\t", readHeader=True, readUnits=False)
		self.sortByCol(self.Columns[0])
		self.UpdateRowIndex()

	def Save(self, FileName):
		self.sortByCol(self.Columns[0])
		self.saveToFile(FileName, writeHeader=True, writeUnits=False)

	def UpdateFromPredecessors(self):
		self.Columns[0].Data=[]
		self.Columns[1].Data=[]
		for wsh in self.watershed.Predecessors:
			self.Columns[0].Data.append(wsh.ProjectName())
			self.Columns[1].Data.append(str(wsh.CalcHistory.CurrentRecord.CalcUUID))
		self.UpdateRowIndex()

	def BestFromPredecessors(self):
		self.Columns[0].Data=[]
		self.Columns[1].Data=[]
		for wsh in self.watershed.Predecessors:
			self.Columns[0].Data.append(wsh.ProjectName())
			self.Columns[1].Data.append(str(wsh.CalcHistory.Summary.BestCalc))
		self.UpdateRowIndex()

	def BaselineFromPredecessors(self):
		self.Columns[0].Data=[]
		self.Columns[1].Data=[]
		for wsh in self.watershed.Predecessors:
			self.Columns[0].Data.append(wsh.ProjectName())
			self.Columns[1].Data.append(str(wsh.CalcHistory.Summary.BaselineCalc))
		self.UpdateRowIndex()
	
	def PredecessorsType(self):
		#["baseline", "best","mix"]
		PredType =  [0,0,0]
		baseuuids = set()
		bestuuids = set()
		for wsh in self.watershed.Predecessors:
			baseuuids.add( str(wsh.CalcHistory.Summary.BaselineCalc) )
			bestuuids.add( str(wsh.CalcHistory.Summary.BestCalc) )
		for auuid in self.Columns[1].Data:
			in12 = False
			if auuid in bestuuids:
				PredType[1] += 1
				in12 = True
			if auuid in baseuuids:
				PredType[0] += 1
				in12 = True
			if not in12:
				PredType[2] += 1
		cnt = len(self.watershed.Predecessors)
		res = [0,0,0]
		if PredType[0] == cnt:
			res[0] = 1
		if PredType[1] == cnt:
			res[1] = 1			
		if PredType[2] == cnt:
			res[2] = 1
		return res		

	def isEqual(self, aWatershedHRUtable):
		if self.RowCount != aWatershedHRUtable.RowCount:
			return False
		self.sortByCol(self.Columns[0])
		aWatershedHRUtable.sortByCol(aWatershedHRUtable.Columns[0])
		return (self.Columns[0].Data == aWatershedHRUtable.Columns[0].Data) and (self.Columns[1].Data == aWatershedHRUtable.Columns[1].Data)

	def UpdateRowIndex(self):
		self.RowIndex = dict(list(zip(self.Columns[0].Data, self.Columns[1].Data)))

class WatershedFolders:
	def __init__(self, watershed):
		self.watershed = watershed
		projDir = self.watershed.ProjectName() + "/"
		subdir = settings.defaultResSubDir + "/" + settings.defaultCaseSubDir
		self.ResultDirectory = "{setupsDir}{projDir}{subdir}".format(setupsDir=settings.setupsDir, projDir=projDir,
																	 subdir=subdir)
		self.HistoryDir = self.ResultDirectory + "/" + settings.HistFolder
		self.HistorySummaryFile = self.HistoryDir + "/HISTORY.txt"
		self.MakeHistoryFolder()

	def MakeHistoryFolder(self):
		if not os.path.exists(self.HistoryDir):
			os.makedirs(self.HistoryDir)

	def ClearHistory(self):
		if os.path.exists(self.HistoryDir):
			shutil.rmtree(self.HistoryDir)

	def ClearSWATCalcFolder(self):
		for root, dirs, files in os.walk(self.ResultDirectory, topdown=True):
			for name in files:
				os.remove(os.path.join(root, name))
			break

	def GetAllCalcRecordsSTRUUID(self):
		f = []
		for (dirpath, dirnames, filenames) in os.walk(self.HistoryDir):
			f = [os.path.splitext(i)[0] for i in filenames if os.path.splitext(i)[1].lower() == ".zip"]
			break
		return f

	def DeleteCalcFiles(self):
		def DeleteCalcFile(FileName):
			rmf = self.ResultDirectory + "/" + FileName
			if os.path.exists(rmf):
				os.remove(rmf)
		print(("DeleteCalcFiles watout.dat"+self.watershed.ProjectName()))
		DeleteCalcFile("watout.dat")
		DeleteCalcFile("output.hru")
		DeleteCalcFile("output.pst")
		DeleteCalcFile("output.rch")
		DeleteCalcFile("output.rsv")
		DeleteCalcFile("output.sed")
		DeleteCalcFile("output.std")
		DeleteCalcFile("output.sub")

	def getRecordFileName(self, auuid):
		return self.HistoryDir + "/" + str(auuid) + ".zip"

class CalcType:
	Calc = -2
	BaseLine = -1
	ZeroMeasure = 0
	Pareto = 1000


class HistoryRecord:
	def __init__(self, aWatershedFolders, LoadCalcUUIDRec=None, RestoreWatout=False):
		self.WatershedFolders = aWatershedFolders
		self.UpstreamWatershedsTable = None
		self.WatershedHRUtable = None
		self.CalcType = CalcType.Calc
		self.NNO3 = None
		self.CalcUUID = None
		self.commentsText = ""
		self.CreateTables()
		if LoadCalcUUIDRec!=None:
			self.Load(LoadCalcUUIDRec,RestoreWatout)

	def getArea(self):
		return self.WatershedHRUtable.TotalArea if self.WatershedHRUtable is not None else None

	def getCost(self):
		return self.WatershedHRUtable.TotalCost if self.WatershedHRUtable is not None else None

	def getLoad(self):
		return self.WatershedHRUtable.TotalLoad if self.WatershedHRUtable is not None else None

	def getLoadReduction(self):
		return self.WatershedHRUtable.TotalLoadReduction if self.WatershedHRUtable is not None else None
	Area = property(getArea, None, None, "Total area.")
	Cost = property(getCost, None, None, "Total cost.")
	NO3Load = property(getLoad, None, None, "Total N-NO3 load.")
	NO3LoadReduction = property(getLoadReduction, None, None, "Total N-NO3 load reduction.")

	def isEqual(self, aHistoryRecord):
		return self.UpstreamWatershedsTable.isEqual(
			aHistoryRecord.UpstreamWatershedsTable) and self.WatershedHRUtable.isEqual(aHistoryRecord.WatershedHRUtable)
	def isBabdWaterQuality(self):
		if self.NNO3 is None:
			return None
		if hasattr(settings,"WaterQualityCriteria"):
			return self.NNO3 > settings.WaterQualityCriteria
	def CreateTables(self):
		self.UpstreamWatershedsTable = UpstreamWatershedsTable(self.WatershedFolders.watershed)
		self.WatershedHRUtable = WatershedHRUtable(self.WatershedFolders.watershed)

	def getNNO3Conc(self):
		self.NNO3 = GetdNNO3Conc(self.WatershedFolders.watershed)

	def getNNO3Load(self):
		self.WatershedHRUtable.CalcNO3Load()

	def IsZeroMeasureCalc(self):
		res = True
		col = self.WatershedHRUtable.getCol(NameOrNr="Measure")
		if col is not None:
			for i in self.WatershedHRUtable.getCol(NameOrNr="Measure").Data:
				if i != 0:
					res = False
					break
		else:
			res = False
		return res

	def getNNO3LoadReduction(self, ZeroMeasureCalc):
		"""
		ZeroMeasureCalc is HistoryRecord object
		"""
		self.WatershedHRUtable.CalcLoadReduction(ZeroMeasureCalc.WatershedHRUtable)

	def PrepareValues(self, ZeroMeasureCalc ):
		self.WatershedHRUtable.UpdateArea()
		self.WatershedHRUtable.UpdateCost()
		self.getNNO3Conc()
		self.getNNO3Load()
		self.getNNO3LoadReduction(ZeroMeasureCalc)
		self.WatershedHRUtable.CalcTotalVals()

	def RestoreWatoutOnly(self, CalcUUID=None):
		calcUUID = CalcUUID if CalcUUID is not None else self.CalcUUID
		if calcUUID is None:
			return False
		CurHistoryFile = self.WatershedFolders.getRecordFileName(calcUUID)
		if os.path.exists(CurHistoryFile):
			calch = zipfile.ZipFile(CurHistoryFile, 'r', zipfile.ZIP_DEFLATED)
			try:
				print(("RestoreWatoutOnly watout.dat {0} {1} {2}".format(self.WatershedFolders.watershed.ProjectName(),str(CalcUUID),str(self.CalcUUID))))
				with open(self.WatershedFolders.ResultDirectory + "/watout.dat", "w") as f:
					f.write(calch.read("watout.dat"))
			finally:
				calch.close()
			return True
		return False

	def RestoreUpstreamNeighbourWatout(self):
		res = True
		for wsh in self.WatershedFolders.watershed.Predecessors:
			pn = wsh.ProjectName()
			uuidstr = self.UpstreamWatershedsTable.RowIndex.get(pn)
			if uuidstr is not None:
				res = res and wsh.CalcHistory.CurrentRecord.RestoreWatoutOnly( CalcUUID = uuid.UUID(uuidstr))
		return res

	def Load(self, CalcUUID, RestoreWatout):
		"""
		Load record from history zip 
		"""
		if CalcUUID == self.CalcUUID:
			if RestoreWatout:
				return self.RestoreWatoutOnly(CalcUUID=CalcUUID)
		self.CalcUUID = CalcUUID if CalcUUID is not None else self.CalcUUID
		if self.CalcUUID is None:
			self.CalcUUID = uuid.uuid1()
			return False
		CurHistoryFile = self.WatershedFolders.getRecordFileName(self.CalcUUID)
		res = False
		if os.path.exists(CurHistoryFile):
			calch = zipfile.ZipFile(CurHistoryFile, 'r', zipfile.ZIP_DEFLATED)
			try:
				if RestoreWatout:
					print(("Load watout.dat {0} {1} {2}".format(self.WatershedFolders.watershed.ProjectName(),str(CalcUUID),str(self.CalcUUID))))
					with open(self.WatershedFolders.ResultDirectory + "/watout.dat", "w") as f:
						f.write(calch.read("watout.dat"))
				self.UpstreamWatershedsTable.Load(FileName=None, StrBuffer= calch.read("upstream.txt"))
				self.WatershedHRUtable.Load(FileName=None, StrBuffer=calch.read("HRU.txt"))
				self.NNO3 = float(calch.read("NNO3.txt"))
				self.CalcType = int(calch.read("CalcType.txt"))
			except:
				import traceback
				traceback.print_exc()
				print(("HistoryRecord.Load exception {0}!!!".format(self.WatershedFolders.watershed.ProjectName())))
				raise NameError("HistoryRecord.Load exception {0}!!!".format(self.WatershedFolders.watershed.ProjectName()))				
				res = False
			else:
				res = True
			finally:
				calch.close()
		return res

	def Save(self):
		if self.CalcUUID is None:
			self.CalcUUID = uuid.uuid1()
		CurHistoryFile = self.WatershedFolders.getRecordFileName(self.CalcUUID)
		calc = zipfile.ZipFile(CurHistoryFile, 'w', zipfile.ZIP_DEFLATED)
		try:
			calc.write(self.WatershedFolders.ResultDirectory + "/watout.dat", "watout.dat")
			calc.writestr("upstream.txt", self.UpstreamWatershedsTable.saveToStringBuffer(True, False))
			calc.writestr("HRU.txt", self.WatershedHRUtable.saveToStringBuffer(True, True))
			calc.writestr("NNO3.txt", str(self.NNO3))
			calc.writestr("Cost.txt", str(self.WatershedHRUtable.TotalCost))
			calc.writestr("Load.txt", str(self.WatershedHRUtable.TotalLoad))
			calc.writestr("LoadReduction.txt", str(self.WatershedHRUtable.TotalLoadReduction))
			calc.writestr("Area.txt", str(self.WatershedHRUtable.TotalArea))
			calc.writestr("CalcType.txt", str(self.CalcType))
			calc.writestr("comments.txt", self.commentsText)
		finally:
			calc.close()


class HistorySummaryFile(configparser.RawConfigParser):
	"""
	[Common]
	Baseline=xxx
	Best=xxx
	Status=xxx
	[Measures]
	[Pareto]
	"""
	def __init__(self, aWatershedFolders, LoadSummary=True):
		configparser.RawConfigParser.__init__(self)
		self.WatershedFolders = aWatershedFolders
		self.MeasuresCalc = dict()
		self.ParetoCalc = dict()
		self.BaselineCalc = None
		self.BestCalc = None
		self.BestCalcNNO3 = None
		self.Optimal = None
		self.CurrentStatus = ""
		self.MakeDefault()
		if LoadSummary:
			self.LoadSummary()

	def writeOption(self, section, option, value):
		if value is not None:
			self.set(section, option, str(value))
		else:
			self.remove_option(section, option)

	def MakeDefault(self):
		self.add_section("Common")
		self.add_section("Measures")
		self.add_section("Pareto")
		self.writeOption("Common", "Status", self.CurrentStatus)

	def LoadSummary(self):
		# with open(self.WatershedFolders.HistorySummaryFile,"r") as f:
		#	self.read(f)
		def ReadValue(section, option, valueFromString):
			if self.has_option(section, option):
				return valueFromString(self.get(section, option))
			else:
				return None
		if os.path.exists(self.WatershedFolders.HistorySummaryFile):
			self.read(self.WatershedFolders.HistorySummaryFile)
			self.BaselineCalc = ReadValue("Common", "Baseline", uuid.UUID)
			self.BestCalc = ReadValue("Common", "Best", uuid.UUID)
			self.CurrentStatus = ReadValue("Common", "Status", str)
			self.BestCalcNNO3 = ReadValue("Common", "BestNNO3conc", float)
			self.Optimal = ReadValue("Common", "Optimal", bool)
			self.MeasuresCalc.clear()
			for (n, v) in self.items("Measures"):
				self.MeasuresCalc.update({int(n): uuid.UUID(v)})
			self.ParetoCalc.clear()
			for (n, v) in self.items("Pareto"):
				self.ParetoCalc.update({int(n): uuid.UUID(v)})


	def SaveSummary(self):
		self.writeOption("Common", "Baseline", self.BaselineCalc)
		self.writeOption("Common", "Best", self.BestCalc)
		self.writeOption("Common", "Status", self.CurrentStatus)
		self.writeOption("Common", "BestNNO3conc", self.BestCalcNNO3)
		self.writeOption("Common", "Optimal", self.Optimal)
		self.remove_section("Measures")
		self.add_section("Measures")
		for (k, v) in list(self.MeasuresCalc.items()):
			self.writeOption("Measures", str(k), str(v))
		self.remove_section("Pareto")
		self.add_section("Pareto")
		for (k, v) in list(self.ParetoCalc.items()):
			self.writeOption("Pareto", str(k), str(v))
		with open(self.WatershedFolders.HistorySummaryFile, "w") as f:
			self.write(f)


class WatershedCalcHistory():
	def __init__(self, watershed, RestoreWatout=True):
		self.WatershedFolders = WatershedFolders(watershed)
		self.Summary = HistorySummaryFile(self.WatershedFolders)
		self.CurrentRecord = HistoryRecord(self.WatershedFolders, LoadCalcUUIDRec=self.Summary.BestCalc, RestoreWatout= RestoreWatout )
	
	def checkHistoryFolderCorrectnes(self):
		flcount = 0
		wcount = 0
		if self.Summary.BaselineCalc is not None:
			if os.path.exists( self.WatershedFolders.getRecordFileName(self.Summary.BaselineCalc) ):
				flcount += 1
			else:
				wcount += 1
		if self.Summary.BestCalc is not None:
			if os.path.exists( self.WatershedFolders.getRecordFileName(self.Summary.BestCalc) ):
				flcount += 1
			else:
				wcount += 1
		for k, calcuuid in list(self.Summary.MeasuresCalc.items()):
			if calcuuid is None:
				wcount += 1
			else:
				if os.path.exists( self.WatershedFolders.getRecordFileName(calcuuid) ):
					flcount += 1
				else:
					wcount += 1
		for k, calcuuid in list(self.Summary.MeasuresCalc.items()):
			if calcuuid is None:
				wcount += 1
			else:
				if os.path.exists( self.WatershedFolders.getRecordFileName(calcuuid) ):
					flcount += 1
				else:
					wcount += 1
		if (flcount==1)and(self.Summary.CurrentStatus!=""):
			wcount +=1
		return (flcount, wcount)
		
	def ReadBestSolution(self,RestoreWatout):
		if self.Summary.BestCalc is not None:
			if self.Summary.BestCalc != self.CurrentRecord.CalcUUID:
				if self.CurrentRecord.Load(self.Summary.BestCalc, RestoreWatout):
					self.Summary.BestCalcNNO3 = self.CurrentRecord.NNO3
					return True
				else:
					return False
			return True
		return False

	def ReadBaselineSolution(self,RestoreWatout=True):
		if self.Summary.BaselineCalc is not None:
			if self.Summary.BaselineCalc != self.CurrentRecord.CalcUUID:
				return self.CurrentRecord.Load(self.Summary.BaselineCalc,RestoreWatout )
			return True
		return False

	def SetCalcType(self, aCalcType=CalcType.Calc):
		self.CurrentRecord.CalcType = aCalcType
		if aCalcType == CalcType.BaseLine:
			self.Summary.BaselineCalc = self.CurrentRecord.CalcUUID
			if self.Summary.MeasuresCalc.get(0) is None:
				self.Summary.MeasuresCalc.update({0: self.CurrentRecord.CalcUUID})
			if self.Summary.BestCalc is None:
				self.Summary.BestCalc = self.CurrentRecord.CalcUUID
			#if (self.Summary.BestCalcNNO3 is None) or (self.Summary.BestCalcNNO3 <= self.CurrentRecord.NNO3):
			#	self.Summary.BestCalc = self.CurrentRecord.CalcUUID
		elif aCalcType == CalcType.ZeroMeasure:
			if (self.Summary.BestCalcNNO3 is None) or (
				self.Summary.BestCalc == self.Summary.BaselineCalc) or (
					self.Summary.BestCalcNNO3 > self.CurrentRecord.NNO3):
				self.Summary.BestCalc = self.CurrentRecord.CalcUUID
				self.Summary.BestCalcNNO3 = self.CurrentRecord.NNO3
			self.Summary.MeasuresCalc.update({0: self.CurrentRecord.CalcUUID})
		elif (aCalcType > CalcType.ZeroMeasure) and (aCalcType < CalcType.Pareto):
			self.Summary.MeasuresCalc.update({aCalcType: self.CurrentRecord.CalcUUID})
		elif aCalcType >= CalcType.Pareto:
			i = len(self.Summary.ParetoCalc)
			print(("debug ",i,str(self.CurrentRecord.CalcUUID)))
			self.Summary.ParetoCalc.update({i: self.CurrentRecord.CalcUUID})

	def ExistsInHistory(self):
		hiit = HistoryRecord(self.WatershedFolders)
		f = self.WatershedFolders.GetAllCalcRecordsSTRUUID()
		for i in f:
			hiit.Load(CalcUUID=uuid.UUID(i), RestoreWatout = False)
			if self.CurrentRecord.isEqual(hiit):
				return uuid.UUID(i)
		return None

	def NewUUID(self):
		return uuid.uuid1()

	def RestoreWatout(self, UUID=None):
		return self.CurrentRecord.RestoreWatoutOnly(UUID)

	def ClearBaselineCalc(self):
		uuidlist=self.WatershedFolders.GetAllCalcRecordsSTRUUID()
		hiit = HistoryRecord(self.WatershedFolders)
		for i in uuidlist:
			hiit.Load(CalcUUID=uuid.UUID(i), RestoreWatout=False)
			if hiit.CalcType == CalcType.BaseLine:
				if self.Summary.BaselineCalc == hiit.CalcUUID:
					self.Summary.BaselineCalc = None
				if self.Summary.BestCalc == hiit.CalcUUID:
					self.Summary.BestCalc = None
				if self.Summary.MeasuresCalc.get(0) == hiit.CalcUUID:
					del self.Summary.MeasuresCalc[0]
			os.remove(self.WatershedFolders.getRecordFileName(hiit.CalcUUID))
		self.Summary.BaselineCalc = None
		self.Summary.CurrentStatus = None
		self.Summary.SaveSummary()

	def RestoreUpstreamNeighbourWatout(self, ReadBaseline=False):
		auuid=self.Summary.BaselineCalc if ReadBaseline else self.CurrentRecord.CalcUUID
		if auuid is None:
			for wsh in self.WatershedFolders.watershed.Predecessors:
				if ReadBaseline:
					# restore baseline upstream
					wsh.CalcHistory.ReadBaselineSolution(True)
				else:
					# restore best upstream
					wsh.CalcHistory.ReadBestSolution(True)
		else:
			for wsh in self.WatershedFolders.watershed.Predecessors:
				pn = wsh.ProjectName()
				uuidstr = self.CurrentRecord.UpstreamWatershedsTable.RowIndex.get(pn)
				if uuidstr is not None:
					if wsh.CalcHistory.CurrentRecord.CalcUUID != uuid.UUID(uuidstr):
						wsh.CalcHistory.CurrentRecord.Load(uuid.UUID(uuidstr), True)
				else:
					return False
		self.CurrentRecord.UpstreamWatershedsTable.UpdateFromPredecessors()
		return True

	def Save(self):
		self.Summary.SaveSummary()
		self.CurrentRecord.Save()

	def isBabdWaterQuality(self):
		if self.ReadBestSolution(False):
			if hasattr(settings,"WaterQualityCriteria"):
				return self.CurrentRecord.isBabdWaterQuality()
			else:
				print("settings.WaterQualityCriteria is not defined!")
		else:
			print(("There are no best calculation for {0} ".format(self.WatershedFolders.watershed.ProjectName())))
		return None

	def PrepareAndSave(self,calcUUID, calcType, calcStatus=""):
		if calcUUID is None:
			self.CurrentRecord.CalcUUID = self.NewUUID()
		else:
			self.CurrentRecord.CalcUUID = calcUUID
		zmUUID = self.Summary.MeasuresCalc.get(0)
		if zmUUID is None:
			zmRecord=self.CurrentRecord
		else:
			zmRecord=HistoryRecord(self.WatershedFolders, zmUUID, False)
		self.CurrentRecord.PrepareValues(zmRecord)
		self.SetCalcType(calcType)
		self.Summary.CurrentStatus = calcStatus
		self.Save()

	def isBaseLineEqualZeroMeasure(self):
		BaseLinehr = HistoryRecord(self.WatershedFolders, self.Summary.BaselineCalc, False)
		BaseLinehr.UpstreamWatershedsTable.UpdateRowIndex()
		for wsh in self.WatershedFolders.watershed.Predecessors:
			baseline_uuid=BaseLinehr.UpstreamWatershedsTable.RowIndex[wsh.ProjectName()]
			if baseline_uuid != str(wsh.CalcHistory.Summary.BestCalc):
				return False
		return True
	def PrepareCostLoadTable(self):
		"""
		return 
		HRUmap ->  {Nr in HRUlist: HRU id] )}

					 measure id1 Nr0, measure id		  measure id2 Nr1, measure id
					      v                      v
		HRUlist -> [[(cost,polutionreduc,0, ID1), (cost,polutionreduc,1,ID2)...], 
					[(),()...]
					....  ]
		"""
		#HRUCostLoad -> dict {HRU.id:{ measure.id:(cost,polutionreduction, applicable)} }
		#or
		#cost,polutionreduction,applicable=HRUCostLoad[HRUid][measureid]
		HRUCostLoad={}
		for cment in self.WatershedFolders.watershed.catchments:
			for hru in cment.HRUs:
				mr=dict()
				for m in ApplyMeasures.SelectedMeasures:
					mr.update({m.ID:(None,None,None)})		
				HRUCostLoad.update( { hru.id:mr} )
		for m in ApplyMeasures.SelectedMeasures:
			calcid=self.Summary.MeasuresCalc.get(m.ID)
			if calcid is None:
				continue
			#print("Read record {0} {1}".format(m.ID,str(calcid)))
			hrec=HistoryRecord(self.WatershedFolders, LoadCalcUUIDRec=calcid, RestoreWatout= False)
			hrec.WatershedHRUtable.UpdateRowIndex()
			hrucol=hrec.WatershedHRUtable.getCol("HRU").Data
			costcol=hrec.WatershedHRUtable.getCol("Cost").Data
			prcol=hrec.WatershedHRUtable.getCol("NO3Reduction").Data
			applcol=hrec.WatershedHRUtable.getCol("Applicable").Data
			areacol=hrec.WatershedHRUtable.getCol("Area").Data
			for i in range(len(hrucol)):
				apl = int(applcol[i])
				HRUdict=HRUCostLoad.get(hrucol[i])
				if HRUdict is not None:
					if (apl==1):
						HRUdict.update({m.ID:(areacol[i]*costcol[i],areacol[i]*prcol[i], apl)})
		HRUlist = []
		HRUmap = {}
		for HRUid, m in list(HRUCostLoad.items()):
			mappl = []
			for mid, data in list(m.items()):
				if data[2] == 1:
					mappl.append( (data[0], data[1], len(mappl), mid) )
			if len(mappl)>1:
				HRUlist.append(mappl)
				HRUmap.update({len(HRUlist)-1:HRUid})				
		return (HRUmap,HRUlist)


