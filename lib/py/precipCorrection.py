# -*- coding: utf-8 -*-
"""
Created on Mon May 12 19:15:56 2014
rountines related to correction of annual average precipitation correction
@author: Juris
"""
#import arcpy
import numpy as np
import pandas as pnd
import settings
import GDAL_helper
import PG_helper

def annualPrecipitationAtStations():
    import observations
    obs = observations.TObservationData()
    obs.ReadFromFile(settings.WEATHER_DATA)
    print("Preparing annual precipitation at stations")
    engine = settings.pg_engine()
    st_list = [st for st in obs.stations.values()]
    id_list = [st.id for st in st_list]
    coords = [(st.x, st.y) for st in st_list]
    df = pnd.DataFrame({settings.AnnualPFieldNames["StationID"]:id_list,settings.AnnualPFieldNames["Precipitation"]:np.zeros(len(id_list), dtype=np.float32)})
    res = GDAL_helper.ExtractValuesFromRaster(settings.AnnualPrecipitationRaster,coords)
    df[settings.AnnualPFieldNames["Precipitation"]] = res
    PG_helper.df_to_postgre(df,settings.AnnualPrecipitationStationtable[0],settings.AnnualPrecipitationStationtable[1],engine)
    print("Annual precipitation at stations prepared")
    engine = None

def calcCatchmentPrecipitation():
    """
     averages catchment precipitation from annual precipitation raster
    """
    APR = settings.setupDataDir+"Rasters\\Precip.catch.tif"
    #GDAL_helper.resampleRaster(settings.AnnualPrecipitationRaster,settings.SlopeFile,bigRD)
    #stat = GDAL_helper.rasterZonalStat(settings.CatchmentIDRaster,bigRD)
    from osgeo import gdal
    GDAL_helper.resampleRaster(settings.CatchmentIDRaster,settings.AnnualPrecipitationRaster,APR,GRA=gdal.GRA_NearestNeighbour)
    stat = GDAL_helper.rasterZonalStat(APR,settings.AnnualPrecipitationRaster)
    del stat["std"]
    loot = settings.CatchmentFileVars["TABLENAME_RASTER_SWAT_ID_LOOKUP"]
    idf = settings.CatchmentFileVars["FIELDNAME_CATCHMENTID"]
    ridf = settings.CatchmentFileVars["FIELDNAME_RASTER_ID"]
    engine = settings.pg_engine()
    #df = pnd.read_sql_query('select * from "{0}".{1}'.format(settings.CatchmentFile[0],loot),con=engine)
    #stat["catchmentid"]=-1
    #df = dict(zip(np.array(df[ridf]),np.array(df[idf])))
    #for index, row in stat.iterrows():
    #    cid = df.get(row[ridf])
    #    if cid is not None:
    #        stat.at[index, idf] = cid
    #PG_helper.DropTable(settings.catchmentPrecipitationtable[1],settings.catchmentPrecipitationtable[0],engine=engine)
    ##objectid,catchmentid,count,area,mean
    tempTbl = (settings.catchmentPrecipitationtable[0],settings.catchmentPrecipitationtable[1]+"_temp")
    stat.to_sql(tempTbl[1],con=engine, schema=tempTbl[0],index=False)
    SQLtxt="""DROP TABLE IF EXISTS {resTBL}; 
    CREATE TABLE {resTBL} AS SELECT p1.{idf},p1.{ridf},p2.count,p2.mean
    FROM {lookupTBL} AS p1 LEFT OUTER JOIN {tempTBL} AS p2 ON (p1.{ridf} = p2.{ridf});
    DROP TABLE IF EXISTS {tempTBL};
    --Query returned successfully in 126 msec.
    """.format(
        resTBL=PG_helper.getCompleteTableName(settings.catchmentPrecipitationtable),
        tempTBL = PG_helper.getCompleteTableName(tempTbl),
        lookupTBL=PG_helper.getCompleteTableName((settings.CatchmentFile[0],loot)),
        idf=idf, ridf=ridf)
    PG_helper.executeSQL(SQLtxt,engine)
    engine=None
    print("Table Catchment by Precipitation is ready")
    
    annualPrecipitationAtStations()


def readCatchmentPrecipitation(self):
    """
    reads catchment precipitation into Tcatchment object
    this is method of TProject
    """
    print("Reading catchment annual precipitation from {0}".format(settings.catchmentPrecipitationtable))
    engine = settings.pg_engine()
    SQLtxt="SELECT {fields} FROM {TBL};".format(
        TBL=PG_helper.getCompleteTableName(settings.catchmentPrecipitationtable),
        fields=",".join([settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],"mean"]) )
    with engine.connect() as con:
        rs = con.execute(SQLtxt)
        for row in rs:
            cid,meanval = row
            ca = self.catchments.get(cid)
            if ca is not None and meanval is not None:
                ca.annualprecipitation = meanval
    engine = None
    #if arcpy.Exists(settings.catchmentPrecipitationtable):
    #    print("Reading catchment annual precipitation from ", settings.catchmentPrecipitationtable)
    #    rows = arcpy.SearchCursor(settings.catchmentPrecipitationtable)
    #    for row in rows:
    #        cid = row.getValue(settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"])
    #        if cid in self.catchments:
    #            self.catchments[cid].annualprecipitation = row.MEAN
    #else:
    #    print("WARNING catchment precipitation table ", settings.catchmentPrecipitationtable, " does not exist!")

def readStationAnnualPrecipitation(self):
    """
    reads annual average precipitation at stations
    this is method of TProject
    """
    self.statprecip = {}
    engine = settings.pg_engine()
    SQLtxt="SELECT {fields} FROM {TBL};".format(
        TBL=PG_helper.getCompleteTableName(settings.AnnualPrecipitationStationtable),
        fields=",".join([settings.AnnualPFieldNames["StationID"],
                         settings.AnnualPFieldNames["Precipitation"]]) )
    with engine.connect() as con:
        rs = con.execute(SQLtxt)
        for row in rs:
            staid,p = row
            st = self.weatherdata.stations.get(staid)
            if st is not None:
                self.statprecip[staid] = p
    engine = None

def updatePrecipCorrection(self):
    """
    function applies precipitation correction as
    relative difference (in percent!) in precipitation between
    catchment annual average precipitation and catchment's assigned station annual average precipitation
    """
    print("Applying annual average precipitation correction")
    row = {}
    #if self.watershed.project.statprecip != None:
    #    for cment in self.watershed.catchments:
    #        if cment.annualprecipitation > 0.0:
    #            cmentstaid = cment.weatherstations['Prec'].id
    #            if cmentstaid in self.watershed.project.statprecip:
    #                statprecip = self.watershed.project.statprecip[cmentstaid]
    #                if statprecip > 0.0:
    #                    reldif = (cment.annualprecipitation/statprecip - 1)*100.0
    #                    # apply the same precipitation correction to each of 12 months
    #                    for i in range(1, 13):
    #                        row["rfinc{0}".format(i)] = reldif
    #                    self.RunUpdateSQL(tablename='sub', SUBBASIN=cment.localsubbasinnr, values=row)

