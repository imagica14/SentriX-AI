import asyncio
from datetime import date
import numpy as np
import pandas as pd
import pytest
from ai_engine.evaluation.cic17 import transform, windows
from ai_engine.evaluation.flow_sequence import threshold
from ai_engine.tests.test_controlled_api import request


def test_no_crossing_or_future_features():
    frame=pd.DataFrame({"Timestamp":pd.date_range("2017-07-03",periods=10,freq="10s").astype(str),
        "Src IP":["192.0.2.1"]*5+["192.0.2.2"]*5,"Dst IP":"192.0.2.3","Dst Port":80,
        "Protocol":6,"Label":["BENIGN"]*4+["DoS"]+["BENIGN"]*4+["DoS"],"Attempted Category":[-1]*9+[1]})
    def samples(df):
        return windows(transform(df,date(2017,7,3))[0])
    x,y,_=samples(frame)
    assert y.tolist()==[1,0]
    np.testing.assert_array_equal(x[0],x[1])
    assert not len(samples(frame.drop([2,7]))[1])
    frame.loc[4,"Dst Port"]=25
    np.testing.assert_array_equal(x,samples(frame)[0])
    with pytest.raises(ValueError):
        threshold(np.zeros(4),np.ones(4))


def test_schema_boundary():
    text=" Timestamp,Src IP,Dst IP,Label,Attempted Category\n2017-07-03 10:00:00,192.0.2.1,192.0.2.2,DoS,1\n"
    assert asyncio.run(request("/predict",text))[0]==422
    code,response=asyncio.run(request("/evidence/preview/network",text))
    assert code==200 and response["events"][0]["category"]=="Benign"
