import json,subprocess,sys,time
def probe(cmd,args,env=None):
    msg=json.dumps({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}})+"\n"
    try:
        p=subprocess.run([cmd]+args,input=msg,capture_output=True,text=True,timeout=90,env=env)
        out=(p.stdout or "")[:200].replace("\n"," ")
        tool = '"tools"' in p.stdout
        print(f"  {cmd} {' '.join(args)} -> rc={p.returncode} tools={tool} {out[:120]}")
    except Exception as e:
        print("  FAIL",cmd,args,type(e).__name__,str(e)[:120])
probe("npx",["-y","blender-mcp"])
probe("npx",["-y","godot-mcp"])
