# -*- coding: utf-8 -*-
import catchments

def SelectAll(project):
	for wsh in project.watersheds.values():
		wsh.Skip = False

def SelectNone(project):
	for wsh in project.watersheds.values():
		wsh.Skip = True

def SelectByName(project, WatershedName=[]):
	if WatershedName is not None:
		if len(WatershedName)==0:
			SelectAll(project)
		else:
			for wsh in project.watersheds.values():
				wsh.Skip = wsh.ProjectName().upper() not in [i.upper() for i in WatershedName]

def SelectBy_f(project, function=lambda x,opt:True, options={}):
	for wsh in project.watersheds.values():
		wsh.Skip = function(wsh,options)

def SelectByGDBval(project, GDBTablePath,WatersheadIDFildName, SelectionFieldName, SelectValue="1"):
	nw = {}
	for wsh in project.watersheds.values():
		nw.update({wsh.id:wsh})
	SelectNone(project)
	#import gdbtools
	#import arcpy
	if arcpy.Exists(GDBTablePath):
		print(("reading selection: {0}".format(GDBTablePath)))
		rows = arcpy.SearchCursor(GDBTablePath)
		for row in rows:
			v = row.getValue(SelectionFieldName)
			if v==SelectValue:
				wshid = row.getValue(WatersheadIDFildName)
				wsh=nw.get(int(wshid))
				if wsh is not None:
					wsh.Skip = False
		del rows


def SelectByGDBid(project, GDBTablePath,WatersheadIDFildName):
	nw = {}
	for wsh in project.watersheds.values():
		nw.update({wsh.id:wsh})
	SelectNone(project)
	#import gdbtools
	#import arcpy
	if arcpy.Exists(GDBTablePath):
		print(("reading selection: {0}".format(GDBTablePath)))
		rows = arcpy.SearchCursor(GDBTablePath)
		for row in rows:
			wshid = row.getValue(WatersheadIDFildName)
			wsh = nw.get(int(wshid))
			if wsh is not None:
				wsh.Skip = False
		del rows
	