import numpy as np


def add_biomarkers(frame):
    result = frame.copy()
    result["TyG_Index"] = np.log(result["LBXTR"] * result["LBXGLU"] / 2)
    result["TyG_BMI"] = result["TyG_Index"] * result["BMXBMI"]
    result["TyG_WC"] = result["TyG_Index"] * result["BMXWAIST"]
    result["TG_HDL_Ratio"] = result["LBXTR"] / result["LBDHDD"]
    result["AST_ALT_Ratio"] = result["LBXSASSI"] / result["LBXSATSI"]
    result["Non_HDL_Cholesterol"] = result["LBXSCH"] - result["LBDHDD"]
    return result
