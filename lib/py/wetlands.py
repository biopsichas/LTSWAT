# -*- coding: utf-8 -*-
"""
Created on Tue May 20 11:33:00 2014

@author: Juris
"""
import settings
def updateWetlands(self):
	"""
	procedure updates wetlands
	## it is assumed that area fraction that drains into wetlands (WET_FR) for each subbasin is equal to ratio of wetland area to total subbasin area
	## wet_NSA is set to total wetland area (multiplier 1/10000 conversion m^2 to ha
	## wetland maximal area (WET_MXSA) is assumed equal to normal area 
	## wetland volumes are calculated assuming constant average (wet_normD) and maximal (wet_maxD) depths
	"""
	print("Updating wetlands in PND table")
	row={}
	for cment in self.watershed.catchments:
		wetarea=sum(hru.area for hru in cment.HRUs if hru.landuse.code in settings.WetlandsVars["WetlandLandUseIDs"])
		try:
			wetarea+=cment.additional_wetland_area ##
		except:
			pass
		row["WET_FR"]=wetarea/cment.totHRUArea
		row["WET_NSA"]=wetarea/cment.totHRUArea*cment.area / 10000.0
		row["WET_MXSA"]=row["WET_NSA"]
		row["WET_NVOL"]=row["WET_NSA"]*settings.WetlandsVars["wet_normD"]
		row["WET_MXVOL"]=row["WET_MXSA"]*settings.WetlandsVars["wet_maxD"]
		row["WET_VOL"]=row["WET_NVOL"]
		self.RunUpdateSQL('pnd',SUBBASIN=cment.localsubbasinnr,values=row)
	self.MDBconnection.connection.commit()
		