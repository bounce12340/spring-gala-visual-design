"""Conservative zh-TW lint; never rewrite source copy."""
CHARACTERS=set("奖关结获领动线规备选择级数现币颁发总额团项请说话时过应弃资园听闪电饼参赛亚军欢进会场")
PHRASES={"软件":"軟體","视频":"影片","屏幕":"螢幕","信息":"資訊","质量":"品質","默认":"預設","打印":"列印","文件夹":"資料夾","鼠标":"滑鼠","链接":"連結","内存":"記憶體","网络":"網路","激活":"啟用"}

def leaves(value,path="content"):
    if isinstance(value,dict):
        for k,v in value.items():
            if k not in {"currency","icon","shape","direction"}:yield from leaves(v,path+"."+k)
    elif isinstance(value,list):
        for i,v in enumerate(value):yield from leaves(v,path+"."+str(i))
    elif isinstance(value,str):yield path,value

def review(request):
    policy=request.get("language",{});locale=policy.get("locale","zh-TW")
    fields=dict(leaves(request["content"]));exceptions={}
    for x in policy.get("exceptions",[]):
        if x["path"] in exceptions or fields.get(x["path"])!=x["text"] or not x["reason"].strip():
            raise ValueError("Invalid verbatim exception: "+x["path"])
        exceptions[x["path"]]=x
    findings=[]
    if locale=="zh-TW":
        for path,value in fields.items():
            if path in exceptions:continue
            chars=sorted(set(value)&CHARACTERS);phrases=[p for p in PHRASES if p in value]
            if chars or phrases:findings.append({"path":path,"text":value,"characters":chars,"phrases":phrases})
    return {"status":"fail" if findings else "not_verified","findings":findings,"verbatim_paths":sorted(exceptions),"locale":locale,"note":"Conservative lint only; no full linguistic certification or automatic rewriting."}
