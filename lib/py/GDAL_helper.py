import os
import numpy as np
import pandas as pnd
from osgeo import ogr, osr,gdal
import rasterio
from rasterio.windows import Window

gdal.UseExceptions()

def removeFileIfExists(FileName):
    if os.path.exists(FileName):
        os.remove(FileName)

def calculateSlope(inputDEM, outputSlopeGTiffRaster):
    res = gdal.DEMProcessing(outputSlopeGTiffRaster,inputDEM, 'slope',
                   band=1, format="GTiff", scale=1, slopeFormat='percent',
                   creationOptions=["COMPRESS=DEFLATE","TILED=YES","BIGTIFF=YES","NUM_THREADS=4"]) #,"NBITS=16" "COMPRESS=DEFLATE"
    res.FlushCache()
    res = None

def copy2GTiffRaster(source,dest,dtype=gdal.GDT_Int32,dest_EPSG=None,initVal=-9999,NoDataVal=-9999,COMPRESS="DEFLATE"):
    GDA2LNP_CONVERSION={1:np.uint8,2:np.uint16,3:np.int16,4:np.uint32,5:np.int32,6:np.float32,7:np.float64,10:np.complex64,11:np.complex128}
    out_raster_ds = None
    raster_ds = gdal.Open(source, gdal.GA_ReadOnly)
    if raster_ds is not None:
        ncol,nrow = raster_ds.RasterXSize,raster_ds.RasterYSize
        proj = raster_ds.GetProjectionRef()
        ext = raster_ds.GetGeoTransform()
        band = raster_ds.GetRasterBand(1)
        nr_dtype = band.DataType if dtype is None else dtype #gdal.GetDataTypeName()
        destdtype = GDA2LNP_CONVERSION[nr_dtype]
        nr_NoDataVal = band.GetNoDataValue() if NoDataVal is None else NoDataVal
        nr_NoDataVal = int(nr_NoDataVal)
        band = None
        raster_ds = None
        memory_driver = gdal.GetDriverByName('GTiff')
        opts=["TILED=YES","BIGTIFF=YES"]
        if COMPRESS is None:
            opts.append("COMPRESS=NONE")
        else:
            opts.append("COMPRESS={0}".format(COMPRESS))
        out_raster_ds = memory_driver.Create(dest, ncol, nrow, 1, nr_dtype, 
                                         options=opts)
        if dest_EPSG is not None:
            sr = osr.SpatialReference()
            sr.ImportFromEPSG(dest_EPSG)
            sr_wkt = sr.ExportToWkt()
            out_raster_ds.SetProjection(sr_wkt)
        else:
            if proj is not None:
                out_raster_ds.SetProjection(proj)
            else:
                raise Exception("projection not defined")
        if ext is not None:
            out_raster_ds.SetGeoTransform(ext)
        else:
            raise Exception("Transform not defined")
        b = out_raster_ds.GetRasterBand(1)
        b.SetNoDataValue(nr_NoDataVal)
        if initVal is not None:
            b.Fill(int(initVal))
        else:
            b.Fill(nr_NoDataVal)
        b = None
        out_raster_ds.FlushCache()
        out_raster_ds = None
        out_raster_ds = gdal.Open(dest, gdal.GA_Update)
    return out_raster_ds


def resampleRaster(src,refdest,dest,bandDataType=None,NoDataVal=None,GRA=gdal.GRA_NearestNeighbour):
    input = gdal.Open(src, gdal.GA_ReadOnly)
    inputProj = input.GetProjection()
    inputTrans = input.GetGeoTransform()
    
    if bandDataType is None:
        inputband = input.GetRasterBand(1)
        bandDataType = inputband.DataType
        if NoDataVal is None:
            NoDataVal = inputband.GetNoDataValue()
        inputband = None
    reference = gdal.Open(refdest, gdal.GA_ReadOnly)
    referenceProj = reference.GetProjection()
    referenceTrans = reference.GetGeoTransform()
    x = reference.RasterXSize 
    y = reference.RasterYSize
    reference = None
    driver= gdal.GetDriverByName('GTiff')
    output = driver.Create(dest,x,y,1,bandDataType,
                           options=["COMPRESS=DEFLATE","TILED=YES","BIGTIFF=YES"])
    output.SetGeoTransform(referenceTrans)
    output.SetProjection(referenceProj)
    if NoDataVal is not None:
        b = output.GetRasterBand(1)
        b.SetNoDataValue(NoDataVal)
    gdal.ReprojectImage(input,output,inputProj,referenceProj,GRA)
    #GRA_NearestNeighbour ,GRA_Bilinear ,GRA_Cubic ,GRA_CubicSpline 
    del input
    del output

def getLayer(fileName,layerName):
    layer = None
    srcDataSet = ogr.Open(fileName)
    if srcDataSet is None:
        raise Exception("Could not open dataset")
    else:
        layer_count = srcDataSet.GetLayerCount()
        if layer_count<1:
            raise Exception("No layers in the dataset")
        else:
            layer = srcDataSet.GetLayerByName(layerName)
    return srcDataSet,layer

def ExtractValuesFromRaster(rasterFile,coords):
    """
    coords = [(x,y) for x, y in zip(geom.x, geom.y)]
    """
    res = None
    with rasterio.open(rasterFile,"r") as src:
        coords1 = np.array([[i[0],i[1]] for i in coords],dtype=np.float32)
        m = np.isnan(coords1[:,0])
        res = rasterio.sample.sample_gen(src,coords1[~m],indexes=1,masked=True)
        res = np.array(list(res)).flatten()
        res1 = np.empty(shape=m.shape[0],dtype=np.float32)
        res1[~m]=res
        res1[m] = np.nan
    return res1

def rasterizeShapes(rasterDataSet, layer, fieldName,constValue=None):
    #!!!!! same  projection
    cVal = 0
    if fieldName is None:
        rasterDrawAtrib = ['ALL_TOUCHED=TRUE']
        cVal=0 if constValue is None else constValue
    else:
        rasterDrawAtrib = ['ALL_TOUCHED=TRUE', 'ATTRIBUTE={0}'.format(fieldName)]
        cVal=0 if constValue is None else constValue
    band=1
    status = gdal.RasterizeLayer(rasterDataSet, [band], layer, 
                                     None, None,  # don't worry about transformations since we're in same projection
                                     [cVal], rasterDrawAtrib)
    if status != 0:
       raise Exception("Error in RasterizeLayer")
    return status

def tabulateArea_2SparseMatrix(zoneRaster,dataRaster,dataRasterMaxIdx=10):
        #from scipy.sparse import coo_matrix,dok_matrix
    from numba import njit
    from numba.core import types
    from numba.typed import Dict
    #from scipy.sparse import dok_matrix
    #res =dok_matrix((zoneRasteMaxIdx,dataRasterMaxIdx),dtype=np.int64)
    #@njit
    #def updateResult(res,z,d):
    #    for i in range(z.shape[0]):
    #        zv = z[i]
    #        di = d[i]
    #        res[zv,di] = res[zv,di]+1
    # The Dict.empty() constructs a typed dictionary.
    # The key and value typed must be explicitly declared.
    res = Dict.empty(
        key_type=types.int64,
        value_type=types.int64,
    )
    @njit
    def updateDict(res,z,d,dataRasterMaxIdx):
        #m = np.logical_and(z!=nodataVal_z, d!=nodataVal_d)
        for i in range(z.shape[0]):
            zv=z[i]
            di = d[i]
            idx = zv*dataRasterMaxIdx+di
            a = res.get(idx)
            if a is None:
                res[idx]=1
            else:
                res[idx]=a+1
    @njit
    def updateArray(res,resIdxZ,resIdxD,resSum,dataRasterMaxIdx):
        i=0;
        for k,v in res.items():
            z = k // dataRasterMaxIdx
            d = k % dataRasterMaxIdx
            resIdxZ[i] = z
            resIdxD[i] = d
            resSum[i] = v
            i+=1
    resMtx = None
    with rasterio.open(zoneRaster,"r") as z_raster:
        data_raster = None
        #resMtx = dok_matrix((1000000000,1000),dtype=np.int64)
        block_windows = z_raster.block_windows(1)
        nodataVal = np.array(z_raster.nodatavals).astype(np.int32)[0]
        with rasterio.open(dataRaster,"r") as d_raster:
            nodataVal1 = np.array(d_raster.nodatavals).astype(np.int32)[0]
            for ji, window in block_windows:
                zarr = z_raster.read(1, window=window).flatten()
                m = zarr!=nodataVal
                if np.any(m):
                    zarr = zarr[m]
                    darr = d_raster.read(1, window=window).flatten()[m]
                    m = darr!=nodataVal1
                    zarr = zarr[m]
                    darr = darr[m]
                    updateDict(res,zarr,darr,dataRasterMaxIdx)
                    ###updateResult(res,zarr,darr)
                    #resMtx[zarr,darr] = resMtx[zarr,darr]+np.ones_like(zarr,dtype=np.byte)
                    #if resMtx is None:
                    #   resMtx = dok_matrix(coo_matrix((np.ones_like(zarr,dtype=np.byte), (zarr, darr)), dtype=np.int64))
                    #else:
                    #    resMtx[row,col] = resMtx[row,col]+data
                    #    #data = np.hstack((np.ones_like(zarr,dtype=np.int64),resMtx.data))
                    #    #row = np.hstack((zarr,resMtx.row))
                    #    #col = np.hstack((darr,resMtx.col))
                    #    #resMtx = coo_matrix((data, (row, col)), dtype=np.int64)
    #idx=np.sort(np.array(list(res.keys()),dtype=np.int32))
    resIdxZ=np.empty(shape=len(res),dtype=np.int32)
    resIdxD=np.empty(shape=len(res),dtype=np.int32)
    resSum=np.empty(shape=len(res),dtype=np.int64)
    updateArray(res,resIdxZ,resIdxD,resSum,dataRasterMaxIdx)
    res = pnd.DataFrame(data={"zone":resIdxZ,"data":resIdxD,"area":resSum})
    #res["raster_id"]=idx
    return res

def tabulateArea(zoneRaster,dataRaster,dataRasterSize=10):
    #from scipy.sparse import coo_matrix,dok_matrix
    from numba import njit
    from numba.core import types
    from numba.typed import Dict

    # The Dict.empty() constructs a typed dictionary.
    # The key and value typed must be explicitly declared.
    res = Dict.empty(
        key_type=types.int32,
        value_type=types.int64[:],
    )
    @njit
    def updateDict(res,z,d,dataRasterSize):
        #m = np.logical_and(z!=nodataVal_z, d!=nodataVal_d)
        for i in range(z.shape[0]):
            zv=z[i]
            a = res.get(zv)
            if a is None:
                a=np.zeros(shape=dataRasterSize,dtype=np.int64)
                res[zv]=a
            a[d[i]] += 1
    @njit
    def updateArray(res,keys,resM):
        for i,k in enumerate(keys):
            resM[i,:] = res[k][:]
    #resMtx = None
    with rasterio.open(zoneRaster,"r") as z_raster:
        data_raster = None
        #resMtx = dok_matrix((1000000000,1000),dtype=np.int64)
        block_windows = z_raster.block_windows(1)
        nodataVal = np.array(z_raster.nodatavals).astype(np.int32)[0]
        with rasterio.open(dataRaster,"r") as d_raster:
            nodataVal1 = np.array(d_raster.nodatavals).astype(np.int32)[0]
            for ji, window in block_windows:
                zarr = z_raster.read(1, window=window).flatten()
                m = zarr!=nodataVal
                if np.any(m):
                    zarr = zarr[m]
                    darr = d_raster.read(1, window=window).flatten()[m]
                    m = darr!=nodataVal1
                    zarr = zarr[m]
                    darr = darr[m]
                    updateDict(res,zarr,darr,dataRasterSize)
                    #resMtx[zarr,darr] = resMtx[zarr,darr]+np.ones_like(zarr,dtype=np.byte)
                    #if resMtx is None:
                    #   resMtx = dok_matrix(coo_matrix((np.ones_like(zarr,dtype=np.byte), (zarr, darr)), dtype=np.int64))
                    #else:
                    #    resMtx[row,col] = resMtx[row,col]+data
                    #    #data = np.hstack((np.ones_like(zarr,dtype=np.int64),resMtx.data))
                    #    #row = np.hstack((zarr,resMtx.row))
                    #    #col = np.hstack((darr,resMtx.col))
                    #    #resMtx = coo_matrix((data, (row, col)), dtype=np.int64)
    idx=np.sort(np.array(list(res.keys()),dtype=np.int32))
    resM=np.empty(shape=(len(res),dataRasterSize),dtype=np.int64)
    updateArray(res,idx,resM)
    res = pnd.DataFrame(resM,columns=list(map(str,np.arange(dataRasterSize))))
    res["raster_id"]=idx
    return res

def rasterZonalStat(zoneRaster,dataRaster=None,calcMean=True,calcStd=True):#,calcMin=True,calcMax=True
    #resData=pnd.DataFrame({"raster_id":[],"count":[],"mean":[],"std":[]});
    from numba import njit
    from numba.core import types
    from numba.typed import Dict
    res = Dict.empty(
        key_type=types.int32,
        value_type=types.float64[:],
    )
    cur_res = Dict.empty(
            key_type=types.int32,
            value_type=types.float64[:],
        )
    @njit()
    def updateDict(res,cur_res,zone,vals,sqrvals):
        cur_res.clear()
        for i,zv in enumerate(zone):
            a = cur_res.get(zv)
            vv = vals[i]
            if a is None:
                a=np.zeros(shape=5,dtype=np.float64)
                a[3]=np.nan
                a[4]=np.nan
                cur_res[zv]=a
            a[0] += 1.0
            a[1] += vv
            a[2] += sqrvals[i]
            a[3] = np.nanmin((a[3],vv))
            a[4] = np.nanmax((a[4],vv))
        for k,v in cur_res.items():
            a = res.get(np.int32(k))
            if a is None:
                a = np.zeros(shape=5,dtype=np.float64)
                a[3]=np.nan
                a[4]=np.nan
                res[k] = a
            a[:3]+=v[:3]
            a[3] = np.nanmin((a[3],v[3]))
            a[4] = np.nanmax((a[4],v[4]))

    @njit
    def updateArray(res,keys,resM):
        for i,k in enumerate(keys):
            a=res[k]
            #resM[i,:]=a[:]
            co = a[0]
            resM[i,0] = co
            mean = a[1]/co
            resM[i,1] = a[1]/co
            resM[i,2] = np.sqrt(a[2]/co - np.power(mean,2))
            resM[i,3] = a[3]
            resM[i,4] = a[4]
    w = Window(0, 0, 1, 1)
    calcMean = True if calcStd else calcMean
    #res_idx = np.array([],dtype=np.int64)
    #res_c= np.array([],np.int64)
    #res_s= np.array([],np.float)
    #res_s2= np.array([],np.float)
    #resData = {"raster_id":res_idx,"count":res_c}
    #calc_Mean = True if calcStd else calcMean
    with rasterio.open(zoneRaster,"r") as z_raster:
        data_raster = None
        block_windows = z_raster.block_windows(1)
        nodataVal = np.array(z_raster.nodatavals).astype(np.int32)[0]
        if (zoneRaster==dataRaster) or (dataRaster is None):
            calcStd = calc_Mean = False
            for ji, window in block_windows:
                zarr = z_raster.read(1, window=window).flatten()
                m = zarr!=nodataVal
                if np.any(m):
                    zarr = zarr[m]
                    updateDict(res,cur_res,zarr,zarr,np.power(zarr,2))
            #        max_nr = res_idx.shape[0]
            #        res_idx,inv_idx = np.unique(np.hstack((res_idx,zarr)),return_inverse=True)
            #        n_res = np.zeros(res_idx.shape,dtype=np.int64)
            #        np.add.at(n_res, inv_idx[:max_nr], res_c)
            #        np.add.at(n_res, inv_idx[max_nr:], 1)
            #        res_c = n_res;
            #resData={"raster_id":res_idx,"count":res_c};
        else:
            with rasterio.open(dataRaster,"r") as d_raster:
                dt1 = d_raster.read(1, window=w)
                dt1 =dt1.dtype
                nodataVal1 = np.array(d_raster.nodatavals).astype(dt1)[0]
                for ji, window in block_windows:
                    zarr = z_raster.read(1, window=window).flatten()
                    m = zarr!=nodataVal
                    if np.any(m):
                        zarr = zarr[m]
                        darr = d_raster.read(1, window=window).flatten()[m]
                        m = darr!=nodataVal1
                        zarr = zarr[m]
                        darr = darr[m]
                        darr2 = np.power(darr,2)
                        updateDict(res,cur_res,zarr,darr,darr2)
                        #max_nr = res_idx.shape[0]
                        #idx,iidx =np.unique(zarr,return_inverse=True)
                        #res_idx,inv_idx =np.unique(np.hstack((res_idx,idx)),return_inverse=True)
                        #loidx = inv_idx[:max_nr]
                        #hiidx = inv_idx[max_nr:]
                        #hiidx = hiidx[iidx]

                        #n_res = np.zeros(res_idx.shape,dtype=np.int64)
                        #np.add.at(n_res, hiidx, 1)
                        #np.add.at(n_res, loidx, res_c)
                        #res_c = n_res
                        #if calc_Mean:
                        #    n_res = np.zeros(res_idx.shape,np.float)
                        #    np.add.at(n_res, hiidx,darr)
                        #    np.add.at(n_res, loidx, res_s)
                        #    res_s = n_res;
                        #if calcStd:
                        #    n_res = np.zeros(res_idx.shape,np.float)
                        #    np.add.at(n_res, hiidx,np.power(darr,2))
                        #    np.add.at(n_res, loidx, res_s2)
                        #    res_s2 = n_res;
                        ### if calcMin:
                        ###c_res_min = np.empty(idx.shape,dtype=np.float)
                        ###c_res_min.np.fill(np.INF)
                        ###np.minimum.at(darr, inv_idx, np.power(darr,2))
                        ### if calcMax:
                        ###c_res_max = np.empty(idx.shape,dtype=np.float)
                        ###c_res_max.np.fill(np.NINF)
                        ###np.maximum.at(darr, inv_idx, np.power(darr,2))
            #resData = {"raster_id":res_idx,"count":res_c}
            #m = mm = co = None
            #if calc_Mean:
            #    m = res_c == 0
            #    mm=~m
            #    co = res_c[mm]
            #    res_s[m] = np.nan
            #    res_s[mm] = res_s[mm]/co
            #    resData["mean"]=res_s
            #if calcStd:
            #    res_s2[m] = np.nan
            #    res_s2[mm] = np.sqrt(res_s2[mm]/co - np.power(res_s[mm],2))
            #    resData["std"]=res_s2
        idx=np.sort(np.array(list(res.keys()),dtype=np.int32))
        resM=np.empty(shape=(len(res),5),dtype=np.float64)
        updateArray(res,idx,resM)
        res = pnd.DataFrame(resM,columns=["count","mean","std","min","max"])
        res["raster_id"]=idx
        return res

#def calcMeanStd(count,sum,sum2=None):
#    m = count == 0
#    resStd = np.empty_like(sum)
#    resStd[m] = np.nan

#    resMean = np.empty_like(sum)
#    resMean[m] = np.nan
#    m = ~m
#    co = count[m]
#    resMean[m]=sum[m]/co
#    resStd[m] = np.sqrt(sum2[m]/co - np.power(resMean[m],2))
#    return resMean,resStd

def rasterLookup(outRaster, inRaster,lookupRasterID,lookupResultVal,noDatValDest=-1):
    """
    """
    from numba import njit,from_dtype
    from numba.core import types
    from numba.typed import Dict
    GDA2LNP_CONVERSION={1:np.uint8,2:np.uint16,3:np.int16,4:np.uint32,5:np.int32,6:np.float32,7:np.float64,10:np.complex64,11:np.complex128}
    NP2GDAL_CONVERSION = {'int8': 1,'int16': 3, 'int32': 5, 'uint8': 1, 'uint32': 4, 'uint16': 2,
                          'complex128': 11, 'complex64': 10, 'float64': 7, 'float32': 6 }
    gdaltype = NP2GDAL_CONVERSION.get(lookupResultVal.dtype.name)
    if gdaltype is None:
        raise Exception(f"rasterLookup:Unsuported data type [{lookupResultVal.dtype.name}]!")
    no_DatValDest= np.array([noDatValDest]).astype(lookupResultVal.dtype)[0]
    copy2GTiffRaster(inRaster,outRaster,dtype=gdaltype,dest_EPSG=None,initVal=no_DatValDest,NoDataVal=no_DatValDest)
    td = Dict.empty(
                key_type=from_dtype(lookupRasterID.dtype),
                value_type=from_dtype(lookupResultVal.dtype),
    )
    @njit
    def fillDict(d,rid,rv):
        for i,id in enumerate(rid):
                d[id] = rv[i]

    @njit
    def fillLookup(d,rsrc,rdest,noDataValsrc,noDataValDst):
        for i,id in enumerate(rsrc):
            if(id!=noDataValsrc):
                v=d.get(id)
                if v is None:
                    rdest[i]=noDataValDst
                else:
                    rdest[i]=v
            else:
                rdest[i]=noDataValDst

    fillDict(td,lookupRasterID,lookupResultVal)
    w = Window(0, 0, 1, 1)
    with rasterio.open(inRaster,"r") as src:
        dtsrc = src.read(1, window=w).dtype
        rdest = np.zeros(0)
        nodataValSrc = np.array(src.nodatavals).astype(dtsrc)[0]
        with rasterio.open(outRaster, 'r+') as dst:
            for ji, window in dst.block_windows(1):
                ar = src.read(1, window=window)
                iniShape = ar.shape
                ar =ar.flatten()
                if rdest.shape!=ar.shape:
                    rdest = np.empty_like(ar,dtype = lookupResultVal.dtype)
                fillLookup(td,ar,rdest,nodataValSrc,no_DatValDest)
                dst.write(rdest.reshape(iniShape), window=window, indexes=1)

def rasterCalc(outRaster,numpyFunction, **namedRasterBands):
    raster_windows=None
    with rasterio.open(outRaster,"r") as src_raster:
        raster_windows = list()
    try:
        rasters = []
        nmarrays={}
        w = Window(0, 0, 1, 1)
        for k,v in namedRasterBands.items():
            rastr = rasterio.open(v,"r")
            dt = rastr.read(1, window=w)
            dt =dt.dtype
            nodataVal = np.array(rastr.nodatavals).astype(dt)[0]
            rasters.append((k,rastr,nodataVal))
            nmarrays[k] = None
            
        with rasterio.open(outRaster, 'r+') as dst:
            dt = dst.read(1, window=w)
            dt =dt.dtype
            nodataVal = np.array(dst.nodatavals).astype(dt)[0]
            for ji, window in dst.block_windows(1):
                mm = None
                allMasked=True
                for k,v,ndv in rasters:
                     ar = v.read(1, window=window)
                     #ar =ar.flatten()
                     m = ar == ndv
                     mm = m if mm is None else np.logical_or(mm,m)
                     #ar[m] = 1
                     nmarrays[k] = ar
                     allMasked = np.all(mm)
                     if allMasked:
                         res = np.empty(mm.shape,dt)
                         res.fill(nodataVal)
                         break
                if not allMasked:
                    res = numpyFunction(**nmarrays).astype(dt)
                    res[mm] = nodataVal
                dst.write(res, window=window, indexes=1)#.reshape(window.height,window.width)
    finally:
        for k,v,ndv in rasters:
            v.close();

def rasterizeShapesTemplateRaster(templateRasterFileName, shapeRasterFileName, shapeDataset,shapeLayer, shapeFieldName,
                                  dataType=gdal.GDT_Int32,constValue=0,noDataValue=0,dest_EPSG=None):
    srcDataSet,layer = getLayer(shapeDataset,shapeLayer)
    catchmentsRasterDataSet = copy2GTiffRaster(templateRasterFileName, shapeRasterFileName,
                                               dataType,dest_EPSG=dest_EPSG,
                                               initVal=noDataValue,NoDataVal=noDataValue)
    status = rasterizeShapes(catchmentsRasterDataSet,layer,shapeFieldName,constValue)
    srcDataSet,layer,catchmentsRasterDataSet = None, None, None
    return status

def interpolateRaster(InRaster, outRaster, oldVals,newVals,leftVal=255,rightVal=255,out_dtype=rasterio.uint8, nodataVal=255,sorted=True):
    if sorted:
        x,y=oldVals,newVals
    else:
        idx = np.argsort(oldVals)
        x,y = oldVals[idx],newVals[idx]
    with rasterio.open(InRaster,"r") as src_raster:
        src_ndv= src_raster.nodatavals[0]
        if os.path.isfile(outRaster):
            with rasterio.open(outRaster, 'r+') as dst:
                outDtype = dst.dtypes[0]
                dst_ndv = dst.nodatavals[0]
                for ji, window in src_raster.block_windows(1):
                    r = src_raster.read(1, window=window)
                    m = r==src_ndv
                    r = np.interp(r, x, y,left=leftVal,right=rightVal).astype(outDtype)
                    r[m] = dst_ndv
                    dst.write(r, window=window, indexes=1)
        else:
            outDtype = out_dtype
            dst_ndv = nodataVal
            with rasterio.open(outRaster, 'w', 
                    driver="GTiff",dtype=outDtype,count=1,compress='DEFLATE',tiled=True,
                    width=src_raster.width, height=src_raster.height, crs=src_raster.crs,
                    transform=src_raster.transform, nodata=dst_ndv) as dst:
                for ji, window in src_raster.block_windows(1):
                    r = src_raster.read(1, window=window)
                    m = r==src_ndv
                    r = np.interp(r, x, y,left=leftVal,right=rightVal).astype(outDtype)
                    r[m] = dst_ndv
                    dst.write(r, window=window, indexes=1)

def reclassifyRaster(InRaster, outRaster, classes,out_dtype=rasterio.uint8, nodataVal=255):
    condlist = []
    classlist = []
    for r in classes:
        print(f"{r[2]}:{r[0]} - {r[1]}")
        #s = s + "{0} {1} {2};".format(r[0],r[1],r[2])
        condlist.append(r[0])
        condlist.append(r[1])
        classlist.append(r[2])
        classlist.append(r[2])
    interpolateRaster(InRaster,outRaster,condlist, classlist,leftVal=nodataVal,rightVal=nodataVal,
                      out_dtype=rasterio.uint8, nodataVal=nodataVal, sorted=True)

def copyRasterData(InRaster, outRaster,out_dtype=rasterio.float32,nodataVal=None):
    with rasterio.open(src_filename, "r") as src_raster:
        src_ndv= src_raster.nodatavals[0]
        if os.path.isfile(outRaster):
            with rasterio.open(dst_filename, 'w+') as dst:
                dst_ndv= dst.nodatavals[0]
                dtype = dst.dtypes[0]
                for ji, window in src_raster.block_windows(1):
                    r = src_raster.read(1, window=window)
                    m = r==src_ndv
                    r = r.astype(out_dtype)
                    r[m] = dst_ndv
                    dst.write(r, window=window, indexes=1)
        else:
            dst_ndv = np.array([src_ndv]).astype(out_dtype)[0] if nodataVal is None else nodataVal
            with rasterio.open(dst_filename, 'w',
                    driver="GTiff",dtype=out_dtype,count=1,compress='DEFLATE',tiled=True,
                    width=src_raster.width, height=src_raster.height, crs=src_raster.crs,
                    transform=src_raster.transform, nodata=dst_ndv
                    ) as dst:
                dtype = dataset.dtypes[0]
                for ji, window in src_raster.block_windows(1):
                    r = src_raster.read(1, window=window)
                    m = r==src_ndv
                    r = r.astype(out_dtype)
                    r[m] = dst_ndv
                    dst.write(r, window=window, indexes=1)
