import settings
import config
import PG_helper

# # # Exemple code to iliustrate and be customized for particular situation
#PG_helper.copyData2Database(schema/management,Tablename/fert,full path to file,source_layer=layer/workbook, geometryType=None)


# # # Loading of planned yields to postgre DB
#filename = "F:\\Setup_20220708\\Data\\CropData\\Update\\DATA_OUT\\planned_yield.csv"
#PG_helper.copyData2Database("management","yield_data_up2022",filename,source_layer=None, geometryType=None)

# # # Loading of atmospheric deposition to postgre DB
#filename = "F:\\Setup_20220708\\Data\\AtmosphericDeposition\\Data\\AtmDep2022.geojson"
#PG_helper.copyData2Database("atm_deposition","atmdep2022",filename)

# # # Loading of small point sources to postgre DB
#filename = "F:\\Setup_20220708\\Data\\Pointsources\\Update_R\\DATA_OUT\\Small_PointSources.txt"
#PG_helper.copyData2Database("point_sources","small_up2021",filename,source_layer=None, geometryType=None)

# # # Loading livestock data to postgre DB
#filename = "F:\\Setup_20220708\\Data\\CropData\\Update\\DATA_OUT\\livestock_by_county.xlsx"
#PG_helper.copyData2Database("management","livestock_data2022",filename,source_layer='Sheet1', geometryType=None)

# # # Loading of melioration layer to postgre DB
# For loading undissolved layer
#filename = "F:\\Setup_20220708\\Data\\MeliorationDb\\Update\\DATA_OUT\\undissolved_meliorated_land2022.gpkg"
#PG_helper.copyData2Database("mel_dr10lt","melioration2022",filename, source_layer='undissolved_meliorated_land2022',geometryType='MULTIPOLYGON')
# For loading dissolved layer
#filename = "F:\\Setup_20220708\\Data\\MeliorationDb\\Update\\DATA_OUT\\dissolved_meliorated_land2022.gpkg"
#PG_helper.copyData2Database("mel_dr10lt","dissolved_melioration2022",filename, source_layer='dissolved_meliorated_land2022',geometryType='MULTIPOLYGON')

# # # Loading of union layer to postgre DB
# filename = r"F:\Setup_20220708\Data\LandUse\landuse.gdb"
# PG_helper.copyData2Database("preproc","union",filename, source_layer='union22',geometryType=None)

# # # Loading landuse code/swatcode lookup table to PG
# filename = r"F:\Setup_20220708\Data\LandUse\Landuse_update\landuse_codes.xlsx"
# PG_helper.copyData2Database("landuse","globallookup2022",filename, source_layer='LookupTable',geometryType=None)

# # # reloads


# # # Loading of small point sources to postgre DB
#filename = "F:\\Setup_20220708\\Data\\Pointsources\\Update_R\\up_to_2023\\DATA_OUT_TOTAL_FINAL\\Small_PointSources.txt"
#PG_helper.copyData2Database("point_sources","small_up2023",filename,source_layer=None, geometryType=None)

# # # Other GIS operations (non-SWAT related)
#filename = "F:\\Setup_20220708\\Data\\MeliorationDb\\Update\\DATA_OUT\\dissolved_meliorated_land2022.gpkg"
#PG_helper.copyData2Database("mel_dr10lt","dissolved_melioration2022",filename, source_layer='dissolved_meliorated_land2022',geometryType='MULTIPOLYGON')

filename = "F:\\Setup_20220708\\Data\\LandUse\\Landuse_update\\CAP landuses\\Outputs\\2023\\Combined_2023.gpkg"
PG_helper.copyData2Database("GIS_operations","CAP_layers_2023",filename,source_layer='Combined_2023',geometryType='MULTIPOLYGON')