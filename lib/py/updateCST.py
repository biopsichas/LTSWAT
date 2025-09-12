# -*- coding: utf-8 -*-
"""
Created on Tue May 20 17:56:55 2014

@author: Juris
"""
# import settings
# from MDBconnection import MDBconnection
# def FillCST(self):
# 	"""
# 	function fills cst table of one mdb setup
# 	forecast regions are assigned to the same meteorological stations as used for WGN preparation
# 	"""
# 	print("Updating CST table for forecasting regions")
# ## update forecast regions of subbasins
# 	row={}
# 	for cment in  self.watershed.catchments:
# 		row["FCST_REG"]=cment.watershed.GetWeatherStationLocalNr('Prec',cment.localsubbasinnr-1)+1 ## forecast region number == precipitation station number
# 		self.RunUpdateSQL('sub',cment.localsubbasinnr,None,row)
# 	self.MDBconnection.connection.commit()
# ## prepare CST table from WGN information
# 	## loop over all weather stations in watershed
# 	cstDB=MDBconnection(settings.CST_TABLE["DB"])		
# 	tablename="cst"
# 	cstfields=self.MDBconnection.fetchTableFieldnames(tablename)
# 	self.MDBconnection.RunSQL('Delete from '+tablename,True)
# 	for stid in self.watershed.weatherstations["Prec"]:
# 		cstDB.RunSQL('select * from {table} where {stfield}={stvalue}'.format(table=settings.CST_TABLE["Table"],stfield=settings.CST_TABLE["StationIDField"],stvalue=stid),commit=False)
# 		data = cstDB.fetchDictone()
# 		for f in cstfields:
# 			if f in data:
# 				row[f]=data[f]
# 		row["FCST_REG"]=self.watershed.weatherstations["Prec"].index(stid)+1
# ##		row["REGION_TITLE"]=self.watershed.project.weatherdata.stations[stid].name
# 		self.RunInsertSQL(tablename,values=row)
# 	cstDB.disconnect()
# 	self.MDBconnection.connection.commit()
		

