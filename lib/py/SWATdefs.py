## swat tables and their types BSN:basin level, SUB - subbasin level, HRU - hru level
ArcSWATTables={
'atmdep':'SUB',
'bsn':'BSN',
'chm':'HRU',
'cio':'BSN',
'bsn':'BSN',
'gw':'HRU',
'hru':'HRU',
'mgt1':'HRU',
'mgt2':'',
'ops':'',
'pnd':'SUB',
'pp':'',
'ppi':'',
'res':'RES',
'rib':'',
'rte':'SUB',
'sep':'HRU',
'sfb':'',
'sno':'SUB',
'sol':'HRU',
'sub':'SUB',
'SubHmd':'',
'SubPcp':'',
'SubTmp':'',
'SubSlr':'',
'SubWnd':'',
#'SubWgn':'SUB',
'swq':'SUB',
'wgn':'',
'wpd':'',
'wus':'SUB',
'wwq':'BSN'}
WeatherTables={ ## dict connects meteo data ids from observations.py with arcswat tables
'T':'SubTmp',
'RHUM':'SubHmd',
'Prec':'SubPcp',
'W10':'SubWnd',
'Solar':'SubSlr'
}
WeatherAbbr={ ## dict connects meteo data ids from observations.py with swat file abbreviations
'T':'tmp',
'RHUM':'hmd',
'Prec':'pcp',
'W10':'wnd',
'Solar':'sol'
}
WGN_Fields={ ## dict with all wgn fields by weather type
'T':["TMPMX1","TMPMX2","TMPMX3","TMPMX4","TMPMX5","TMPMX6","TMPMX7","TMPMX8","TMPMX9","TMPMX10","TMPMX11","TMPMX12","TMPMN1","TMPMN2","TMPMN3","TMPMN4","TMPMN5","TMPMN6","TMPMN7","TMPMN8","TMPMN9","TMPMN10","TMPMN11","TMPMN12","TMPSTDMX1","TMPSTDMX2","TMPSTDMX3","TMPSTDMX4","TMPSTDMX5","TMPSTDMX6","TMPSTDMX7","TMPSTDMX8","TMPSTDMX9","TMPSTDMX10","TMPSTDMX11","TMPSTDMX12","TMPSTDMN1","TMPSTDMN2","TMPSTDMN3","TMPSTDMN4","TMPSTDMN5","TMPSTDMN6","TMPSTDMN7","TMPSTDMN8","TMPSTDMN9","TMPSTDMN10","TMPSTDMN11","TMPSTDMN12"],
'RHUM':["DEWPT1","DEWPT2","DEWPT3","DEWPT4","DEWPT5","DEWPT6","DEWPT7","DEWPT8","DEWPT9","DEWPT10","DEWPT11","DEWPT12"],
'Prec':["RAIN_YRS","PCPMM1","PCPMM2","PCPMM3","PCPMM4","PCPMM5","PCPMM6","PCPMM7","PCPMM8","PCPMM9","PCPMM10","PCPMM11","PCPMM12","PCPSTD1","PCPSTD2","PCPSTD3","PCPSTD4","PCPSTD5","PCPSTD6","PCPSTD7","PCPSTD8","PCPSTD9","PCPSTD10","PCPSTD11","PCPSTD12","PCPSKW1","PCPSKW2","PCPSKW3","PCPSKW4","PCPSKW5","PCPSKW6","PCPSKW7","PCPSKW8","PCPSKW9","PCPSKW10","PCPSKW11","PCPSKW12","PR_W1_1","PR_W1_2","PR_W1_3","PR_W1_4","PR_W1_5","PR_W1_6","PR_W1_7","PR_W1_8","PR_W1_9","PR_W1_10","PR_W1_11","PR_W1_12","PR_W2_1","PR_W2_2","PR_W2_3","PR_W2_4","PR_W2_5","PR_W2_6","PR_W2_7","PR_W2_8","PR_W2_9","PR_W2_10","PR_W2_11","PR_W2_12","PCPD1","PCPD2","PCPD3","PCPD4","PCPD5","PCPD6","PCPD7","PCPD8","PCPD9","PCPD10","PCPD11","PCPD12","RAINHHMX1","RAINHHMX2","RAINHHMX3","RAINHHMX4","RAINHHMX5","RAINHHMX6","RAINHHMX7","RAINHHMX8","RAINHHMX9","RAINHHMX10","RAINHHMX11","RAINHHMX12"],
'W10':["WNDAV1","WNDAV2","WNDAV3","WNDAV4","WNDAV5","WNDAV6","WNDAV7","WNDAV8","WNDAV9","WNDAV10","WNDAV11","WNDAV12"],
'Solar':["SOLARAV1","SOLARAV2","SOLARAV3","SOLARAV4","SOLARAV5","SOLARAV6","SOLARAV7","SOLARAV8","SOLARAV9","SOLARAV10","SOLARAV11","SOLARAV12"]
}

## SLSUBBSN lookup table
## many thanks to R Srinivasan
#Slope length is calculated based on average slope of the hru as a look up table
#if slope is 0-2% slope the slope length is 121m
#2-5% slope, sl is 90m
#5-8% slope  sl is 60m
#8-15% slope sl is 25m
#15-25% slope sl is 15m
#> 25% slope is 9m
SLSUBBSN_ranges=[(0.0,2.0,121.0),(2.0,5.0,90.0),(5.0,8.0,60.0),(8.0,15.0,25.0),(15.0,25.0,15.0),(25.0,100.0,9.0)]

