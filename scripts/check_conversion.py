"""Run in the temporary ONNX evaluation environment."""
import numpy as np
from ai_engine.evaluation.onnx_parity import convert,Candidate


class Fixture:
    split="<="
    def num_feature(self):
        return 1

    def dump_model(self):
        branch=dict(split_feature=0,threshold=.5,decision_type=self.split,missing_type="None",
                    left_child=dict(leaf_value=1.),right_child=dict(leaf_value=-1.))
        trees=[branch,dict(leaf_value=0.),dict(leaf_value=-2.)]
        return dict(num_class=3,objective="multiclass num_class:3",average_output=False,
                    tree_info=[dict(tree_index=i,tree_structure=t) for i,t in enumerate(trees)])


def check():
    fixture=Fixture()
    candidate=Candidate(convert(fixture))
    values=[[.5],[np.nextafter(.5,1.)]]
    expected=np.exp([[1,0,-2],[-1,0,-2]])
    expected/=expected.sum(axis=1,keepdims=True)
    np.testing.assert_allclose(candidate.predict_proba(values),expected,rtol=1e-12)
    fixture.split="=="
    for run in (lambda:convert(fixture),lambda:candidate.predict_proba([[np.nan]])):
        try:
            run()
        except ValueError:
            continue
        raise AssertionError("Expected unsupported input to fail closed")


if __name__=="__main__":
    check()
    print("ONNX boundaries, constants and refusal checks passed")
