import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from development_cases import QUESTION_STATES, load_cases, load_expanded_answers, public_case, select_case
from question_walkthroughs import load_post_training_code, load_walkthroughs

BASE = Path(__file__).parent

REFERENCES = {
    'attention': ['Transformer 原论文', 'https://arxiv.org/abs/1706.03762'],
    'flash': ['FlashAttention 原论文', 'https://arxiv.org/abs/2205.14135'],
    'paged': ['PagedAttention 原论文', 'https://arxiv.org/abs/2309.06180'],
    'vllm': ['vLLM 优化与调度文档', 'https://docs.vllm.ai/en/latest/configuration/optimization/'],
    'cuda': ['NVIDIA CUDA 编程指南', 'https://docs.nvidia.com/cuda/archive/13.0.0/pdf/CUDA_C_Programming_Guide.pdf'],
    'grpo': ['Hugging Face TRL · GRPO', 'https://huggingface.co/docs/trl/main/grpo_trainer'],
    'dpo': ['Hugging Face TRL · DPO', 'https://huggingface.co/docs/trl/main/dpo_trainer'],
    'dapo': ['DAPO 原论文', 'https://arxiv.org/abs/2503.14476'],
    'gspo': ['GSPO 原论文', 'https://arxiv.org/abs/2507.18071'],
    'mcp': ['MCP 协议规范', 'https://modelcontextprotocol.io/specification/latest'],
    'ogl': ['Khronos OpenGL 4.6 规范', 'https://registry.khronos.org/OpenGL/specs/gl/glspec46.core.pdf'],
    'unity': ['Unity Profiler 官方文档', 'https://docs.unity3d.com/Manual/Profiler.html'],
    'ik': ['Epic · IK Rig Retargeting', 'https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-animation-retargeting-in-unreal-engine'],
    'nanite': ['Epic · Nanite 虚拟化几何', 'https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine'],
    'qwen35': ['Qwen3.5-35B-A3B 官方配置', 'https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/main/config.json'],
    'langgraph': ['LangGraph 官方文档 · Interrupts', 'https://docs.langchain.com/oss/python/langgraph/interrupts'],
    'dspark': ['DeepSeek · DSpark 论文', 'https://arxiv.org/abs/2607.05147'],
}

REF_MATCH = {
    '因果注意力和多头': ('attention',), 'Transformer 残差与 Decoder': ('attention',),
    'FlashAttention 和 Online Softmax': ('flash',), 'PagedAttention 与物理页表': ('paged',),
    'Continuous Batching、Chunked Prefill 与调度': ('vllm',), '推理服务框架与对照': ('vllm',),
    'GPU Kernel、GEMM 与 Tail Effect': ('cuda',), 'CUDA 执行模型与 shared bank 冲突': ('cuda',),
    'CUDA Streams、Graph 与死锁排查': ('cuda',), 'GRPO 和组内相对优势': ('grpo',),
    'DPO 与偏好对': ('dpo',), 'DAPO、GSPO、Dr.GRPO': ('dapo','gspo'),
    'MCP 接入、动态工具和协议状态': ('mcp',),
    '混合注意力的 KV 与状态缓存': ('qwen35',),
    'DSpark、DFlash 与动态验证': ('dspark',),
}

FOCUS_REF = [(r'重定向', 'ik'), (r'VAO|OpenGL|std140|光栅化|渲染管线', 'ogl'),
             (r'Profiler|滚动列表', 'unity'), (r'Nanite', 'nanite')]

GENERIC = {'训练与推理模式', '指标、评测集与 LLM Judge', '幻觉、失败样本与可追溯性', '数据构造和验收',
           'Agent 评测、裁判校准与归因', '服务可靠性、消息和流量治理', 'C++、生命周期、容器与内存',
           '线程、异步、死锁与并发', 'Python、Java 与框架材料', '模型路由、网关和降级',
           '指标、日志、Trace 与告警', 'Prompt 设计和结构化返回', '从候选人经历如实回答'}

PERSONAL = re.compile(r'你(?:们)?(?:这个|那个|的|当时|之前|实际|用|做|负责|写|训|实现|说|提到)|实习|你项目|简历|你是怎么|你为什么|你的角色|发表|论文|你最近|选的|项目里|做过',re.I)
UNAVAILABLE = re.compile(r'未(?:公开|披露).{0,6}(?:哪[一条个]|题目|完整题|具体题|名称|题干)|只聊|无手撕|手撕算法题[（(]二选一[）)]$|手撕代码还得|问问面试官|上来先两道手撕|更多见图片|全程.{0,8}闲聊|原帖.{0,8}没(?:写|给)',re.I)
FOLLOW_FRAGMENT = re.compile(r'^(?:(?:然[后後]|你?|再|那|所以|另外|追问|具体|他们|你们|那你|这|这个|它|两者|两种|第二个)[，,：:\s]*){0,3}(?:怎么|如何|为什么|什么|有没有|有没|还有什么|还做了|是否|用什么|为什么要|效果|有什么|能不能|能否)(?:.{0,18})[？?。]?$',re.I)
COMPARISON = re.compile(r'区别|差异|比较|对比|优劣|取舍|相比|vs\b|怎么选|选型',re.I)
ANAPHORIC = re.compile(r'^(?:[一二三四五\d]+[、.，]\s*)?(?:它|这|那|又|所以|然后|各自|各有|分别适合|第二[个层]|为什么可以|还能|还可以|还有什么|有什么区别|有什么代价|具体怎么做|怎么定义|怎么解决|怎么计算|会出现什么|能举|能不能用|补充|两个同时|如何处理)',re.I)
CHITCHAT = re.compile(r'秋裤塞袜的踏实感|我非常推荐大家在面试结束|知道自己已经寄了|最大的感受是|写面经时我是|手撕代码还得偶尔练练|课题组项目，不怎么相关|不理解为什么推荐岗位jd|都是给大家参考|无手撕。体感',re.I)
VERIFICATION = re.compile(r'怎么证|怎样证|验证|评估|指标|测量|消融|收益|效果|准确率|成功率|测试集|测试',re.I)
INCIDENT = re.compile(r'异常|排查|下降|出错|失败|失效|不稳定|修复|排障|根因',re.I)
MEASUREMENT = re.compile(r'多少|怎么算|如何计算|怎么算|什么比例|吞吐|复杂度|多少数据',re.I)


@dataclass
class Topic:
    name: str
    pattern: re.Pattern
    text: str
    language: str
    code: str
    group: str


def topics_from_files():
    topics=[]
    for group in ('code','model','agent','infra','supplement','interview'):
        path=BASE / f'answers-{group}.txt'
        if not path.exists():
            continue
        for block in re.split(r'^## ',path.read_text(encoding='utf8'),flags=re.M)[1:]:
            heading, body = block.strip().split('\n',1)
            title, pattern=heading.split('｜',1)
            match=re.search(r'~~~([a-z]+)\n(.*?)\n~~~',body,re.S)
            text=body[:match.start()].strip() if match else body.strip()
            topics.append(Topic(title,re.compile(pattern,re.I | re.ASCII),text,match[1] if match else '',match[2] if match else '',group))
    return topics


def direct_answers(filename):
    answers={}
    path=BASE / filename
    if not path.exists():
        return answers
    splits=re.split(r'^\[([^\]\n]+)\]\s*\n',path.read_text(encoding='utf8'),flags=re.M)
    for article_id, body in zip(splits[1::2], splits[2::2]):
        answers[article_id]={}
        for row in body.strip().splitlines():
            if row.strip():
                index, text=row.split('|',1)
                answers[article_id][int(index)-1]=text
    return answers


def topic_scores(q, a, topics):
    text=q['text']
    role=a['role']
    scores={}
    for i, topic in enumerate(topics):
        hits={m[0].lower() for m in topic.pattern.finditer(text)}
        if not hits:
            continue
        score=max(5+min(len(s),18) for s in hits)+2*min(len(hits)-1,3)
        if topic.name in GENERIC:
            score-=4
        if q['lane']=='手写与推导' and (topic.group=='code' or topic.code):
            score+=5
        if topic.group=='code' and not q['lane']=='手写与推导' and not re.search('手撕|手写|算法|现场|实现|写一个',text):
            score-=3
        if role in {'AI Infra','高性能计算'} and topic.group=='infra':
            score+=2
        if role in {'后训练','基础模型','视觉算法','Agentic RL'} and topic.group=='model':
            score+=2
        if role=='Agent 开发' and topic.group=='agent':
            score+=2
        scores[i]=score
    return dict(sorted(scores.items(),key=lambda item:-item[1]))


ROLE_EVIDENCE = {
    '技术美术':'明确引擎和目标平台，准备作品演示或管线截图，比较相同素材的视觉质量、帧时间或制作时间。',
    '图形渲染':'交代渲染路径、GPU 和固定场景，以抓帧和 GPU 毫秒定位开销，同时给画质或数值对照。',
    '基础模型':'说明数据和模型版本，固定计算预算对比域内 loss 与独立评测；区分工程吞吐和能力收益。',
    '后训练':'说明基座、数据、训练信号和 baseline，给 holdout 分桶结果，区分训练损失与实际正确率。',
    '视觉算法':'说明图像、视频或视觉任务的输入与指标，按尺度、遮挡或时长分桶，给真机或视觉消融结果。',
    'Agent 开发':'讲清端到端输出、工具权限与失败回退，用统一任务集比较成功率、P95、步骤数与成本。',
    'Agentic RL':'固定环境和采样预算，按难度报告成功率、有效奖励组、轨迹成本和失败后的恢复率。',
    'AI Infra':'固定模型、硬件、请求长度和并发，分别报告 TTFT、TPOT、goodput 与峰值显存。',
    '高性能计算':'固定卡型、数据类型、张量尺寸和基线，给 kernel 时间、带宽或吞吐，与数值误差一起报告。',
}


def format_for_question(q, a, is_personal, titles):
    raw=q['text']
    if is_personal:
        if MEASUREMENT.search(raw):
            point='说出你实测的配置、分母与单位。用可复现的日志或表格填上实际值，没测到的项可以现场给估算口径。'
        elif INCIDENT.search(raw):
            point='用真实的「症状 → 如何排除其他因素 → 单项修复 → 回归」讲一个案例，明确你负责的改动。'
        elif COMPARISON.search(raw):
            point='说出你当时可选的方案、首要约束和取舍，用真实对照交代最终选型。'
        else:
            point='用自己的项目交代目标、你的模块、一个实现细节和结果。原帖只能提供面试场景，个人分工与数字用你的真实记录。'
        if VERIFICATION.search(raw) or MEASUREMENT.search(raw):
            return point+ROLE_EVIDENCE[a['role']]
        return point
    if len(titles)>=2 and COMPARISON.search(raw):
        return '口述时按同一维度比较各方案，例如机制、开销和适用条件，最后给一个会改变选型的边界。'
    if VERIFICATION.search(raw):
        return ROLE_EVIDENCE[a['role']]
    return ''


def fallback(q, a, anchor):
    text=q['text']
    detail=ROLE_EVIDENCE[a['role']]
    if UNAVAILABLE.search(text):
        return '原帖只公开了考察方向或部分条件。应先补齐接口、输入范围和目标，再根据约束选方案，并用小输入验证边界。'
    if re.search(r'测试|指标|改进|提升|消融|优化|效果|收益',text):
        return f'我会选择当时改动最大的一项，给出改动前可复现的基线，在同一输入和预算下只切换这一项。把整体结果和最受影响的切片都报出来，再说一个仍然失败的例子。{detail}'
    if re.search(r'项目.{0,6}(?:输入|背景|目标)|为什么.{0,7}做|做什么|负责|工作|贡献',text):
        return '我会先给出一个真实请求或样本，说明它以前在哪里卡住、想交付什么，再界定自己的模块，给一个关键选择和一项可复现的结果。团队成果和个人改动分别描述，项目数据用实际记录。'
    if re.search(r'集成|接入|兼容|上线|落地|部署|新版本',text):
        return '我会先固定输入、输出和版本契约，做小流量或离线回放对照。验证异常路径和可回滚性后逐步放量。保留原版本、记录可比较的两套指标，并对边界条件补回归。'
    if re.search(r'证据|样本|数据|标注|来源',text):
        return '我会说明来源、采样单位和字段格式，展示一个从原始记录到训练或评测记录的最小样本。按来源和难度抽审质量，保留版本，近重复和可能泄漏评测的样本先隔离。'
    if INCIDENT.search(text):
        return f'我会用一个真实的坏样例，先保留日志和输入复现，以正常 case 做配对，定位第一个偏离的步骤。单独修改该步骤后用原样例与新回归集重跑。{detail}'
    if re.search(r'框架|开源|语言|项目规模|参与|几张卡|几个月|多久|是否.{0,4}实习',text):
        return '直接报实际框架和版本、项目阶段、资源配置或时间范围，再说自己具体使用或修改了哪个环节。遇到追问时用一个调用或实验作证，项目私有配置可以给真实量级与公开的测量口径。'
    if re.search('负责|介绍|怎么做|怎么实现|设计|项目|业务|落地|工作|作用|经历',text):
        return f'我会从真实业务输入和期望输出说起，给出模块接口和选择理由，沿一次请求或一条样本讲通正常路径与失败处理。{detail}'
    if MEASUREMENT.search(text):
        return f'先写出统计量的单位、分子和分母，再说明采样窗口。确切数值取自实验记录，估算时把关键假设写出来。{detail}'
    if COMPARISON.search(text):
        return f'原帖这句省略了一个或多个比较条件。先把比较对象和输入固定，再用同一组指标讲机制差异，给出在什么边界会改选另一种方案。{detail}'
    if anchor:
        return f'如果这里沿用了同轮「{anchor}」的设定，可以先确认被追问的是哪一步，再用该步骤的输入、输出和一个失效边界回答。{detail}'
    return '原帖这个记录缺少明确的讨论对象或项目细节。现场先复述要确认的对象，给出自己项目中的实际做法和一个可核对的例子。'


def chosen_topics(scores, topics, q):
    if not scores:
        return []
    ranked=list(scores)
    top=ranked[0]
    if scores[top] < 4:
        return []
    ask_multiple=bool(COMPARISON.search(q['text']) or re.search(r'[？?].{3,}|以及|分别|[,，].{4,}[？?]',q['text']))
    limit=3 if ask_multiple and len(q['text'])>=45 else 2 if ask_multiple else 1
    cutoff=max(6,scores[top]-(7 if ask_multiple else 4))
    chosen=[i for i in ranked if scores[i]>=cutoff]
    if not chosen:
        chosen=[top]
    if len(chosen)>=2 and topics[chosen[1]].name in GENERIC and not ask_multiple:
        return chosen[:1]
    return chosen[:limit]


def contextual_anchor(pos, a, all_scores, topics):
    questions=a['questions']
    q=questions[pos]
    if not ANAPHORIC.search(q['text']) and not FOLLOW_FRAGMENT.match(q['text']) and not q.get('followup'):
        return '', []
    locations=range(max(0,pos-3),pos)
    order=sorted((i for i in locations if questions[i]['round']==q['round']),reverse=True)
    for i in order:
        if questions[i]['lane']=='手写与推导' and q['lane']!='手写与推导':
            continue
        keys=[key for key,value in all_scores[i].items() if value>=9 and topics[key].name not in GENERIC and topics[key].group!='code']
        if keys and len(questions[i]['text'])<=92:
            return questions[i]['text'], keys[:1]
    return '', []


def study_data(data):
    topics=topics_from_files()
    development_cases=load_cases()
    expanded_answers=load_expanded_answers()
    walkthroughs=load_walkthroughs('post-training-answers.txt') | load_walkthroughs('role-walkthroughs.txt')
    focus=json.loads((BASE/'focus-answers.json').read_text(encoding='utf-8'))
    data['focusGuides']=focus['guides']
    for article_id, rows in focus['answers'].items():
        for number, (topic, spoken) in enumerate(rows, 1):
            if not spoken.strip() or (article_id, number) in walkthroughs:
                raise ValueError(f"Empty or duplicate focus answer for {article_id} / {number}")
            guide=focus['guides'][topic]
            walkthroughs[article_id, number]={
                'mode':'逐题详解', 'development':guide['development'],
                'walkthrough':{'spoken':spoken}, 'focusGuide':topic,
            }
    post_training_code=load_post_training_code()
    manual={}
    for name in ('visual-answers.txt','case-answers.txt','detailed-answers.txt'):
        for article_id, answers in direct_answers(name).items():
            manual.setdefault(article_id, {}).update(answers)
    counts=Counter()
    for article in data['articles']:
        scores=[topic_scores(q,article,topics) for q in article['questions']]
        theme_weights=Counter(i for item in scores for i in list(item)[:1] if topics[i].name not in GENERIC)
        if theme_weights:
            article['answerThemes']=[topics[i].name for i,_ in theme_weights.most_common(3)]
        for index, q in enumerate(article['questions']):
            key=(article['id'], q.get('recordId', index + 1))
            answer=walkthroughs.pop(key, None)
            if article['id'].startswith('case-focus-') and not answer:
                raise ValueError(f"Missing focus answer for {key}")
            if answer is None and article['role']=='后训练' and q.get('auditState')!='excluded':
                raise ValueError(f"Missing post-training answer for {key}")
            if answer:
                if answer['development'] not in development_cases:
                    raise ValueError(f"Unknown development case for {key}")
                code=next((snippet for prefix,snippet in post_training_code.items() if q['text'].startswith(prefix)), None)
                if code:
                    answer['code']=code
                q['answer']=answer
                counts['逐题详解']+=1
                continue
            text=q['text']
            expanded=next((body for prefix, body in expanded_answers if text.startswith(prefix)), None)
            topical_index=next(iter(scores[index]), None)
            primary_topic=topics[topical_index].name if topical_index is not None and scores[index][topical_index]>=8 else ''
            development='' if UNAVAILABLE.search(text) else select_case(q,article['role'],primary_topic,development_cases)
            extra={'development':development} if development else {}
            if q.get('auditState','direct') not in QUESTION_STATES|{'pending'}:
                expanded=None
            answer=expanded or manual.get(article['id'],{}).get(q.get('recordId', index + 1) - 1)
            if answer:
                if article['role'] in {'技术美术','图形渲染'}:
                    refs=[key for pattern,key in FOCUS_REF if re.search(pattern,text,re.I)]
                else:
                    refs=list(dict.fromkeys(ref for i in list(scores[index])[:1] for ref in REF_MATCH.get(topics[i].name,())))
                    if 'Qwen3.5-35B-A3B' in text and 'qwen35' not in refs:
                        refs.append('qwen35')
                    if 'LangGraph' in text or 'Command(resume=' in answer:
                        refs.append('langgraph')
                q['answer']={'mode':'逐题详解','text':answer,'refs':refs,**extra}
                if expanded:
                    q['answer']['expanded']=True
                counts['逐题详解']+=1
                continue
            selected=chosen_topics(scores[index],topics,q)
            anchor,neighbor=contextual_anchor(index,article,scores,topics)
            unclear=not selected
            personal=bool(PERSONAL.search(text)) and ('项目' in q['lane'] or re.search(r'你(?:们|的|当时|之前|用|做|负责|写|训|实现)|问我|问了',text))
            if UNAVAILABLE.search(text) and not selected:
                mode='原帖条件有限'
                sections=[]
            elif unclear and neighbor:
                mode='结合前后题'
                sections=neighbor
            elif selected:
                mode='项目作答示例' if personal else '参考解答'
                sections=selected
            else:
                mode='项目作答示例' if personal and len(text)>12 else '条件式作答'
                sections=[]
            built={'mode':mode,**extra}
            if sections:
                built['topics']=sections
                if mode=='结合前后题':
                    built['anchor']=anchor
                    built['text']='如果这句沿用上面提到的设定，可以接着这样答。'
                hint=format_for_question(q,article,personal,[topics[i].name for i in sections])
                if hint:
                    built['hint']=hint
            else:
                built['text']=fallback(q,article,anchor if mode in ('原帖条件有限','条件式作答') else '')
            q['answer']=built
            counts[mode]+=1
        for q in list(article['questions']):
            if not article.get('audit') and CHITCHAT.search(q['text']) and q['answer']['mode']!='逐题详解':
                counts[q['answer']['mode']]-=1
                counts['移除原帖闲聊']+=1
                article['questions'].remove(q)
    if walkthroughs:
        raise ValueError(f"Detailed answers without matching questions: {list(walkthroughs)}")
    data['answerTopics']=[{'title':t.name,'text':t.text,'code':t.code,'language':t.language,'refs':REF_MATCH.get(t.name,())} for t in topics]
    data['answerReferences']=REFERENCES
    data['developmentCases']={key:public_case(case) for key,(case,_,_) in development_cases.items()}
    data['answerCounts']=dict(counts)
    return data
