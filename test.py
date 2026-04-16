from wa_gdal import *

def exemple_1():
    # Data parameters
    rasters_path = 'example/data'
    name_format = 'PROBAV_S1_TOC_{0}_100M_V001.tif'
    start_date = '2015-08-01'
    end_date = '2016-07-28'
    latlim = [11.4505, 11.4753]
    lonlim = [108.8605, 108.8902]
    cellsize = 0.00099162627
    nc_path = r'example/ndvi_probav.nc'
    rasters_path_out = r'example/output_rasters_gc_1'

    # HANTS parameters
    nb = 365
    nf = 3
    low = -1
    high = 1
    HiLo = 'Lo'
    fet = 0.05
    delta = 0.1
    dod = 1

    # Run
    run_HANTS(rasters_path, name_format, start_date, end_date, latlim, lonlim, cellsize, nc_path, nb, nf, HiLo, low, high, fet, dod, delta, 4326, -9999.0, rasters_path_out)

    # Check fit
    point = [108.87, 11.47]
    ylim = [-1, 1]
    plot_point(nc_path, point, ylim)

def exemple_2():
    #Example 2 - Run processes separately
    import wa_gdal

    # Create netcdf file
    rasters_path = 'example/data'
    name_format = 'PROBAV_S1_TOC_{0}_100M_V001.tif'
    start_date = '2015-08-01'
    end_date = '2016-07-28'
    latlim = [11.4505, 11.4753]
    lonlim = [108.8605, 108.8902]
    cellsize = 0.00099162627
    nc_path = 'example/ndvi_probav.nc'

    create_netcdf(rasters_path, name_format, start_date, end_date, latlim, lonlim, cellsize, nc_path)

    # Run HANTS for a single point
    nb = 365
    nf = 3
    low = -1
    high = 1
    HiLo = 'Lo'
    fet = 0.05
    delta = 0.1
    dod = 1

    point = [108.87, 11.47]
    df = HANTS_singlepoint(nc_path, point, nb, nf, HiLo, low, high, fet, dod, delta)
    print(df)

    # Run HANTS
    HANTS_netcdf(nc_path, nb, nf, HiLo, low, high, fet, dod, delta)

    # Check fit
    ylim = [-1, 1]
    plot_point(nc_path, point, ylim)

    # Export rasters
    rasters_path_out = 'example/output_rasters_gc_2'
    export_tiffs(rasters_path_out, nc_path, name_format)


if __name__ == '__main__':
    #exemple_1()
    exemple_2()