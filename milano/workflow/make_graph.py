"""Write the explicit version-2 local functions and visual graph."""
import json
from pathlib import Path


def build():
    ingress={"role":"reference","id":"case","label":"Fit / angle seed / excursions", "asset_type":"text",
             "width":285,"data":{"out":"21 1001 16"},
             "inputs":[dict(id="in",type="text",label="21 1001 16")],
             "outputs":[dict(id="out",type="text",label="Settings")]}
    ops=[]
    edges=[]
    subjects=[]
    def link(src,target,port,dtype):
        edges.append(dict(id=f"line{len(edges)}",from_node_id=src,
                          from_port_id="out" if src=="case" else "out_0",
                          to_node_id=target,to_port_id=port,type=dtype))
    def operator(name,title,arg_sources,outlabel,dtype="text"):
        inputs=[]
        for key,src in arg_sources.items():
            inputs.append(dict(id="in_"+key,label=key,required=True,type="text"))
            link(src,name,"in_"+key,"text")
        outputs=[dict(id="out_0",type=dtype,output_index=0,label=outlabel)]
        ops.append(dict(id=name,role="operator",kind="fn",fn=name,label=title,width=254,
                        inputs=inputs,outputs=outputs,data={}))
    def terminal(name,title,src,dtype,width):
        subjects.append(dict(id=name,label=title,role="subject",asset_type=dtype,width=width,
                             inputs=[dict(id="in",label=title,type=dtype)],
                             outputs=[dict(id="out",label=title,type=dtype)],data={}))
        link(src,name,"in",dtype)

    operator("choose","1   Verify target and inputs",{"query":"case"},"Common case")
    operator("learned_map","A   Integrate fitted map",{"case":"choose"},"Updated learned score")
    operator("time_warp","B   Invert time-warp CDF",{"case":"choose"},"Updated analytical score")
    operator("hide_mask","C   Hide the disc from B",{"case":"choose"},"Diagnostic only")
    operator("align","2   Check all three branches",{"learned":"learned_map","warp":"time_warp","diagnostic":"hide_mask"},"Verified case")
    operator("compare","3   Compare before and after",{"case":"align"},"Measured changes")
    operator("chart","4   Highlight new excursion",{"case":"align"},"Plot","image")
    terminal("summary","Paired results","compare","text",470)
    terminal("visual","One more excursion","chart","image",570)
    return dict(name="Milano | One more excursion",schema_version="2",
                references=[ingress],operators=ops,subjects=subjects,edges=edges)


if __name__=="__main__":
    p=Path(__file__).with_name("workflow.json")
    p.write_text(json.dumps(build(),indent=2)+"\n")
