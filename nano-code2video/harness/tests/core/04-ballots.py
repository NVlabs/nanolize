# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
import base64
assert lib.votes_for([(None,False),('',True),('tie',True),('?',True),('L',True)])==[0,1,1], 'absence counted as tie'
lib.pace=lambda:None
lib.C.CFG=dict(judge_inline=False,control_share=0)  # this test is about judges that open their pictures with a Read tool
s=module()
for i in range(6):
    (run/f'homes/med/{i}').mkdir(parents=True)
pics=[]
for color, name in [('red','LEFT.png'),('green','RIGHT.png')]:
    p=root/name
    subprocess.run([ff,'-v','error','-f','lavfi','-i',f'color={color}:s=32x32','-frames:v','1',p],check=True)
    pics.append((p,name))
seats=[]
valid=dict(better='R',reason='The red wall is distracting.')
def exercise(seat,model,initial,second,same):
    def deliver(n,a,premature):
        d=run/'s'/n
        task=lib.C.SUB[n]
        assert task['kind']==model
        shutil.copytree(d/'inputs',d/'gen')
        (d/'work').unlink()
        (d/'work').symlink_to('gen')
        write(d/'work/answer.json',a)
        events=[]
        def block(mid,name,ident,data):
            events.append(dict(type='assistant',message=dict(id=mid,content=[dict(type='tool_use',id=ident,name=name,input=data)])))
        for p,f in pics:
            assert (d/'work'/f).read_bytes()==p.read_bytes()
            block('m','Read',f,dict(file_path=f))
            image=dict(type='image',source=dict(type='base64',media_type='image/png',data=base64.b64encode(p.read_bytes()).decode()))
            events.append(dict(type='user',message=dict(content=[dict(type='tool_result',tool_use_id=f,content=[image])])))
        block('m' if premature else 'm2','StructuredOutput','out',a)
        events.append(dict(type='result',structured_output=a,is_error=False))
        (d/'log/events.jsonl').write_text('\n'.join(map(json.dumps,events)))
        return record(d,kind=model)
    q=(seat,'Which?',pics,'better_schema.json',model)
    lib.judge(*q[:4],model=model)
    def wait(names):
        seats.extend(names)
        return {n:deliver(n,initial if n==seat else second,same and n==seat) for n in names}
    lib.wait=wait
    return lib.judged([q])[seat]
assert exercise('a','claude',valid,valid,True)==valid and seats==['a','ar']
assert exercise('b','claude',valid,None,False)==valid and seats[-1]=='b'
# Wording is noted in the log and never drops a ballot: the pictures were attached (Codex) or read before the answer (Claude).
missing=dict(better='L',reason='I cannot see the right image.')
assert exercise('c','codex',missing,missing,False)==missing and seats[-1]=='c'
unseen=dict(valid,reason='I had no pictures.')
assert exercise('d','claude',unseen,valid,False)==unseen and seats[-1]=='d'
# The order of events stays the hard rule, whatever the words: an answer given in the message that asks for the pictures is dropped.
assert exercise('f','claude',unseen,valid,True)==valid and seats[-2:]==['f','fr']
assert exercise('e','codex',{'better':'L'},valid,False)==valid and seats[-2:]==['e','er']
assert len(seats)==9
spec=lib.read_json(lib.JUDGE/'better_schema.json')
for phrase in ["I didn't receive any images", "images were not provided", "I can’t see the pictures", "No files attached", "both pictures are missing",
               "I don't have access to the pictures.", "The images didn't load.", "I could only see the filenames",
               "I have no visual input for either side.", "I have not seen either image."]:
    assert lib.valid_answer(dict(valid,reason=phrase),spec) and lib.wording(dict(valid,reason=phrase)),phrase
for phrase in ['The wall has a placeholder texture.','No frame shows a clear splice.']:
    assert lib.valid_answer(dict(valid,reason=phrase),spec) and not lib.wording(dict(valid,reason=phrase)),phrase
assert not lib.valid_answer(dict(valid,reason=' '),spec) and not lib.valid_answer(dict(valid,better='?'),spec)
def stops(f):
    try: f()
    except s.NoBallot: return
    raise AssertionError('empty panel yielded winner')
stops(lambda:s.standings(['a','b'],[],{}))
x=dict(check=dict(rules_failed=[]))
vote=[(dict(better_frame='L',more_things='R',finer_detail='tie'),False,'f1','frame')]
stops(lambda:s.decide(x,x,[],[]))
stops(lambda:s.decide(x,x,vote,[]))
assert s.decide(x,dict(x),vote,[('tie',False)])[0] is x
assert s.standings(['a','b'],[('n',None,None,None,None,True,'a','b')],{'n':{'better':'L'}})[0]=='b'
