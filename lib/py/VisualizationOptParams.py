# -*- coding: utf-8 -*-
import OptimizationHelper
import CalcHistory
#import gdbtools
#import arcpy
import ApplyMeasures
import SelectRegion
import calculation
import common


def NodesToTable(project):
	"""Save  to arcmap table.   
	"""
	featureClass="r:\\AAA\\optim\\py\\PARID.gdb/PARID"
	gdbtools.CreateTable(featureClass)
	gdbtools.AddField(featureClass, "CID","LONG" )
	gdbtools.AddField(featureClass, "PARTID","LONG" )
	gdbtools.AddField(featureClass, "NonOptPredCount","LONG" )
	gdbtools.AddField(featureClass, "NonOptSuccCount","LONG" )
	arcpy.DeleteRows_management(featureClass)	
	rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		row = rows.newRow()
		row.CID=wsh.id
		row.PARTID=wsh.PartNr
		row.NonOptPredCount=wsh.NonOptPredCount
		row.NonOptPredCount=wsh.NonOptSuccCount
		rows.insertRow(row)
	del rows

def ExpotrOptimisationResultsToTable(GDBTable, project):
	pass

def ExportWatershedCurveToTable(GDBTable,watershed):
	pass

def GetMeasuresTable(GDBpath, Filepath):
	pass
def GetBrancesTable(GDBpath, Filepath):
	pass
def GetStatusTable(GDBpath, Filepath):
	pass
def GetHRULevelTable(BrancID, GDBpath, Filepath, UseSelection):
	pass
def GetWatershedLevelTable(BrancID, GDBpath, Filepath, UseSelection):
	pass

def ExportBaselineSummaryFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=[CalcHistory.historyWatershedVars[i] for i in [0,3,5,6,7,8,9]]):
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		if wsh.CalcHistory.ReadBaselineSolution(RestoreWatout=False):
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(historyVars[i].GetFromHistoryF(wsh.CalcHistory)) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, historyVars[i].GetFromHistoryF(wsh.CalcHistory))
				rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportBestSummaryFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=[CalcHistory.historyWatershedVars[i] for i in [0,3,5,6,7,8,9]]):
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		if wsh.CalcHistory.ReadBestSolution(RestoreWatout=False):
			if wsh.CalcHistory.Summary.BestCalc == wsh.CalcHistory.Summary.MeasuresCalc.get(0):
				wsh.CalcHistory.CurrentRecord.WatershedHRUtable.TotalCost = None
				wsh.CalcHistory.CurrentRecord.WatershedHRUtable.TotalLoadReduction = None
			rowval = [historyVars[i].GetFromHistoryF(wsh.CalcHistory) for i in cdr]
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(rowval[i]) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, rowval[i])
				rows.insertRow(row)
	if featureClass!="":
		del rows
def ExportZeroMeasureSummaryFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=[CalcHistory.historyWatershedVars[i] for i in [0,3,5,6,7,8,9]]):
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		msruuid = wsh.CalcHistory.Summary.MeasuresCalc.get(0)
		if (msruuid is not None) and ( wsh.CalcHistory.CurrentRecord.Load(msruuid,RestoreWatout=False)):
			rowval = [historyVars[i].GetFromHistoryF(wsh.CalcHistory) for i in cdr]
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(rowval[i]) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, rowval[i])
				rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportAllSummaryFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=[CalcHistory.historyWatershedVars[i] for i in [0,3,5,6,7,8,9]]):
	SelectRegion.SelectByName(project,watershednamelist)
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		for k,v in list(wsh.CalcHistory.Summary.MeasuresCalc.items()):
			wsh.CalcHistory.CurrentRecord.Load( CalcUUID=v, RestoreWatout=False)
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(historyVars[i].GetFromHistoryF(wsh.CalcHistory)) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, historyVars[i].GetFromHistoryF(wsh.CalcHistory))
				rows.insertRow(row)

		for k,v in list(wsh.CalcHistory.Summary.ParetoCalc.items()):
			wsh.CalcHistory.CurrentRecord.Load( CalcUUID=v, RestoreWatout=False)
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(historyVars[i].GetFromHistoryF(wsh.CalcHistory)) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, historyVars[i].GetFromHistoryF(wsh.CalcHistory))
				rows.insertRow(row)
	if featureClass!="":
		del rows


def ExportParetoSummaryFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=[CalcHistory.historyWatershedVars[i] for i in [0,3,5,6,7,8,9]]):
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)

	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		for k,v in list(wsh.CalcHistory.Summary.ParetoCalc.items()):
			wsh.CalcHistory.CurrentRecord.Load( CalcUUID=v, RestoreWatout=False)
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					row=[str(historyVars[i].GetFromHistoryF(wsh.CalcHistory)) for i in cdr]
					ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				row = rows.newRow()
				for i in cdr:
					row.setValue(historyVars[i].Name, historyVars[i].GetFromHistoryF(wsh.CalcHistory))
				rows.insertRow(row)
	if featureClass!="":
		del rows

def ModifyStatus(watershed):
	addstatus = ["Improved by upstream", "Modified by upstream"]
	if watershed.CalcHistory.Summary.Optimal != True:
		return True
	st1 = ["best possible solution applied:","There are NO applicable measures. Best possible solution applied"]
	if watershed.CalcHistory.Summary.CurrentStatus in st1:
		return True
	

	bsl = CalcHistory.HistoryRecord(
			watershed.CalcHistory.WatershedFolders, None, False)
	if not bsl.Load(watershed.CalcHistory.Summary.BaselineCalc, False):
		bsl = None			
	bst = CalcHistory.HistoryRecord(watershed.CalcHistory.WatershedFolders,None, False)
	if not bst.Load(watershed.CalcHistory.Summary.BestCalc,False):
		bst = None
	if watershed.CalcHistory.Summary.MeasuresCalc == None:
		msr0uuid = None
	else:
		msr0uuid =  watershed.CalcHistory.Summary.MeasuresCalc.get(0)
	if (bsl is None) or (bst is None) or (msr0uuid is None):
		watershed.CalcHistory.Summary.CurrentStatus = "Incorrect result"
		return False
	wqcrit = 2.3
	if bst.CalcUUID!=msr0uuid:
		if (bst.NNO3<=wqcrit):
			watershed.CalcHistory.Summary.CurrentStatus = "Good: optimization finished"
			return True
		else:
			uponss = len(watershed.Predecessors)
			for wsh in watershed.Predecessors:
				if (wsh.CalcHistory.Summary.CurrentStatus in st1):
					uponss -= 1
			if uponss>0:	
				watershed.CalcHistory.Summary.CurrentStatus = "upstream optimisation necessary:"
				return True
			else:					
				watershed.CalcHistory.Summary.CurrentStatus = st1[0]
				return True
	if bst.CalcUUID != bsl.CalcUUID:
		if (bst.NNO3<=bsl.NNO3):
			if (bst.NNO3<=wqcrit):
				if(bsl.NNO3>wqcrit):
					watershed.CalcHistory.Summary.CurrentStatus = "Good: Improved by upstream"
					return True
				else:
					watershed.CalcHistory.Summary.CurrentStatus = "Good: Modifies by upstream"
					return True
			else:
				return True
	else:
		#print("Best == baseline")
		return True

	
def ExportStatusFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = ""):	
	SelectRegion.SelectByName(project,watershednamelist)
	historyVars=[CalcHistory.historyWatershedVars[3],CalcHistory.historyWatershedVars[1]]
	cdr=list(range(len(historyVars)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=["-","-"]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print("Preparing baseline result in:" + featureClass)
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)
	
	hl = calculation.getHierarchyLevels(project)
	for i in hl:
		for wsh in i:
			ModifyStatus(wsh)	
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		#print "Processing:",wsh.ProjectName()
		if txtFileName != "":
			with open(txtFileName,"a") as ftxt:
				row=[str(historyVars[i].GetFromHistoryF(wsh.CalcHistory)) for i in cdr]
				ftxt.write("\t".join(row) + "\n")
		if featureClass!="":
			row = rows.newRow()
			for i in cdr:
				row.setValue(historyVars[i].Name, historyVars[i].GetFromHistoryF(wsh.CalcHistory))
			rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportSelectedMeasures(txtFileName = "", featureClass = ""):
	import ApplyMeasures
	VarsDesc=(	CalcHistory.HistoryVarDecript(type(""),"name","","TEXT",None),				
				CalcHistory.HistoryVarDecript(type(1), "id", "","LONG",None),	
				CalcHistory.HistoryVarDecript(type(1.0), "Cost", "Euro/m^2/year","DOUBLE",None),	
				CalcHistory.HistoryVarDecript(type(""), "joined", "","TEXT",None),		
				CalcHistory.HistoryVarDecript(type(""), "description", "","TEXT",None))
	cdr = list(range(len(VarsDesc)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[VarsDesc[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[VarsDesc[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print(("Export selected measures in:" + featureClass))
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, VarsDesc[i].Name, VarsDesc[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)	
	if txtFileName != "":
		with open(txtFileName,"a") as ftxt:
			for m in ApplyMeasures.SelectedMeasures:
				jm = [mm.ID for mm in m.JoinedMeasures if mm.ID!=m.ID]
				row=[m.Name, str(m.ID), str(m.Cost),str(jm) if len(jm)>0 else "-", m.__doc__ ]
				ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		for m in ApplyMeasures.SelectedMeasures:
			jm = [mm.ID for mm in m.JoinedMeasures if mm.ID!=m.ID]
			rowVal=[m.Name, m.ID, m.Cost, str(jm) if len(jm)>0 else "-", m.__doc__]
			row = rows.newRow()
			for i in cdr:
				row.setValue(VarsDesc[i].Name, rowVal[i])
			rows.insertRow(row)
		del rows

def ExportHRUCatchmentWatershedTable(project, watershednamelist = [], txtFileName = "", featureClass = ""):
	SelectRegion.SelectByName(project, watershednamelist)	
	VarsDesc=(	CalcHistory.HistoryVarDecript(type(1),"HRU","","LONG",None),							#0
				CalcHistory.HistoryVarDecript(type(1), "Catchment", "","LONG",None),					#1
				CalcHistory.HistoryVarDecript(type(1), "Watershed", "","LONG",None),					#2
				CalcHistory.HistoryVarDecript(type(""), "ProjectName", "","TEXT",None))					#3
	cdr = list(range(len(VarsDesc)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[VarsDesc[i].Name for i in cdr]
			ftxt.write("\t".join(row) + "\n")
			row=[VarsDesc[i].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print(("Export HRU Catchment Watershed Table in:" + featureClass))
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, VarsDesc[i].Name, VarsDesc[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)	
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		if not wsh.CalcHistory.ReadBestSolution(RestoreWatout=False):
			continue
		hruid = wsh.CalcHistory.CurrentRecord.WatershedHRUtable.Columns[0].Data
		if txtFileName != "":
			with open(txtFileName,"a") as ftxt:
				for hru in hruid:
					row=[str(hru), str(wsh.id), str(wsh.id), wsh.ProjectName() ]
					ftxt.write("\t".join(row) + "\n")
		if featureClass!="":
			for hru in hruid:
				rowVal=[hru, wsh.id, wsh.id, wsh.ProjectName()]
				row = rows.newRow()
				for i in cdr:
					row.setValue(VarsDesc[i].Name, rowVal[i])
				rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportBaselineHRUFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=CalcHistory.historyHRUVars):
	"""
	call OptimizationHelper.PrepareProjectForOptimisation(project) at first
	:param project: 
	:param watershednamelist: 
	:param txtFileName: 
	:param featureClass:
	:param historyVars:
	:return:
	"""
	SelectRegion.SelectByName(project,watershednamelist)
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in range(len(historyVars))]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in range(len(historyVars))]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print(("Preparing baseline result in:" + featureClass))
		gdbtools.CreateTable(featureClass)
		for i in range(len(historyVars)):
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		if wsh.CalcHistory.ReadBaselineSolution(RestoreWatout=False):
			columnsData=[]
			for i in range(len(historyVars)):
				columnsData.append( wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol(historyVars[i].Name).Data)
			cdr=list(range(len(columnsData)))
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					for rowNr in range(wsh.CalcHistory.CurrentRecord.WatershedHRUtable.RowCount):
						row=[str(columnsData[i][rowNr]) for i in cdr]
						ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				for rowNr in range(wsh.CalcHistory.CurrentRecord.WatershedHRUtable.RowCount):
					row = rows.newRow()
					for i in cdr:
						row.setValue(historyVars[i].Name, columnsData[i][rowNr])
					rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportBestHRUFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=CalcHistory.historyHRUVars):
	"""
	call OptimizationHelper.PrepareProjectForOptimisation(project) at first
	:param project: 
	:param watershednamelist: 
	:param txtFileName: 
	:param featureClass:
	:param historyVars:
	:return:
	"""
	SelectRegion.SelectByName(project,watershednamelist)
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[historyVars[i].Name for i in range(len(historyVars))]
			ftxt.write("\t".join(row) + "\n")
			row=[historyVars[i].Units for i in range(len(historyVars))]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print(("Preparing baseline result in:" + featureClass))
		gdbtools.CreateTable(featureClass)
		for i in range(len(historyVars)):
			gdbtools.AddField(featureClass, historyVars[i].Name, historyVars[i].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		if wsh.CalcHistory.ReadBestSolution(RestoreWatout=False):
			columnsData=[]
			for i in range(len(historyVars)):
				colData = wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol(historyVars[i].Name).Data
				if historyVars[i].Name in ["Cost","NO3Reduction"]:
					apl = wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol("Applicable").Data
					for ii in range(len(apl)):
						colData[ii] = None if apl[ii] != 1 else colData[ii]					
				columnsData.append( colData)
			cdr=list(range(len(columnsData)))	
			if txtFileName != "":
				with open(txtFileName,"a") as ftxt:
					for rowNr in range(wsh.CalcHistory.CurrentRecord.WatershedHRUtable.RowCount):
						row=[str(columnsData[i][rowNr]) for i in cdr]
						ftxt.write("\t".join(row) + "\n")
			if featureClass!="":
				for rowNr in range(wsh.CalcHistory.CurrentRecord.WatershedHRUtable.RowCount):
					row = rows.newRow()
					for i in cdr:
						row.setValue(historyVars[i].Name, columnsData[i][rowNr])
					rows.insertRow(row)
	if featureClass!="":
		del rows

def ExportMeasuresCalcHRUFromHistory(project, watershednamelist = [], txtFileName = "", featureClass = "", 
							historyVars=CalcHistory.historyHRUVars):
	"""
	call OptimizationHelper.PrepareProjectForOptimisation(project) at first
	:param project: 
	:param watershednamelist: 
	:param txtFileName: 
	:param featureClass:
	:param historyVars:
	:return:
	"""	
	SelectRegion.SelectByName(project,watershednamelist)
	columnsdef={}
	NameList=[CalcHistory.historyHRUVars[0].Name]
	columnsdefL=[[None,CalcHistory.historyHRUVars[0],None]]
	for i in range(len(ApplyMeasures.SelectedMeasures)):
		m = ApplyMeasures.SelectedMeasures[i]
		for v in historyVars:
			if v.Name!="HRU":
				ll=[m,v,None]
				NameList.append("{0}_M{1}".format(v.Name,m.ID))
				it=columnsdef.get(m.ID)
				if it!= None:
					it.append(ll)
				else:
					columnsdef.update( {m.ID:[ll]} )
				columnsdefL.append(ll)
	cdr=list(range(len(columnsdefL)))
	if txtFileName != "":
		common.CreateFileDirectory(txtFileName)
		with open(txtFileName,"w") as ftxt:
			row=[NameList[i] for i in cdr]
			ftxt.write("\t".join(row) + "\n")			
			row=[columnsdefL[i][1].Units for i in cdr]
			ftxt.write("\t".join(row) + "\n")
	if featureClass!="":
		gdbtools.DeleteTable(featureClass)
		print(("Preparing masures calculation result in:" + featureClass))
		gdbtools.CreateTable(featureClass)
		for i in cdr:
			gdbtools.AddField(featureClass, NameList[i], columnsdefL[i][1].DBType)
		arcpy.DeleteRows_management(featureClass)
		rows = arcpy.InsertCursor(featureClass)
	for wsh in project.watersheds.values():
		if wsh.Skip:
			continue
		for i in cdr:
			columnsdefL[i][2] = None
		print(("Processing watershed:", wsh.ProjectName()))
		for k,id in list(wsh.CalcHistory.Summary.MeasuresCalc.items()):
			if wsh.CalcHistory.CurrentRecord.Load(id, False):
				wsh.CalcHistory.CurrentRecord.WatershedHRUtable.sortByCol(
					wsh.CalcHistory.CurrentRecord.WatershedHRUtable.Columns[0])
				if columnsdefL[0][2] is None:
					columnsdefL[0][2]=wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol(columnsdefL[0][1].Name).Data
				item=columnsdef[k]
				for i in range(len(item)):
					colData = wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol(item[i][1].Name).Data
					if item[i][1].Name in ["Cost","NO3Reduction"]:
						apl = wsh.CalcHistory.CurrentRecord.WatershedHRUtable.getCol("Applicable").Data
						for ii in range(len(apl)):
							colData[ii] = None if apl[ii] != 1 else colData[ii]					
					item[i][2] = colData
		if columnsdefL[0][2] is None:
			continue
		#for i in cdr:
		#	if columnsdefL[i][2] is not None:
		#		if len(columnsdefL[i][2])!=len(columnsdefL[0][2]):
		#			print("Ne odinakovie!!!!!")
		#			print(columnsdefL[i][1].Name, len(columnsdefL[i][2]))
		rowCount=len(columnsdefL[0][2])
		if txtFileName != "":
			with open(txtFileName,"a") as ftxt:
				for rowNr in range(rowCount):
					row=[str(columnsdefL[i][2][rowNr]) if columnsdefL[i][2] is not None else ""  for i in cdr]
					ftxt.write("\t".join(row) + "\n")
		if featureClass!="":
			for rowNr in range(rowCount):
				row = rows.newRow()
				for i in cdr:
					row.setValue(NameList[i],columnsdefL[i][2][rowNr] if columnsdefL[i][2] is not None else None)
				rows.insertRow(row)
	if featureClass!="":
		del rows
