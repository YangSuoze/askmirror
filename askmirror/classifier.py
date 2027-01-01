"""One primary intent per submission. Only the returned label is persisted."""

import re
import unicodedata

LABELS = ("question", "correction", "task", "other")
ZH = dict(zip(LABELS, ("提问", "纠正", "需求/命令", "其他")))

# Ignore fenced code, block quotes and context attached by editors. Limit the
# analyzed prefix so large pastes have bounded influence on the submit hook.
FENCE = re.compile(r"^\s*(```|~~~)")
CONTEXT = re.compile(r"^\s*<(pasted_content|ide_selection|ide_opened_file)\b", re.IGNORECASE)
INLINE = re.compile(r"`[^`\n]{1,500}`|https?://\S+")
ACK = re.compile(
    r"(?:好[哒的啊吧]?|嗯+|行|是的?|收到|知道了|明白了?|懂了|可以|谢谢你?|感谢|赞|辛苦了|"
    r"thanks?(?: you)?|thank you|ok(?:ay)?|got it|yep|yes|looks good|great|cool|[👍🙏]+)[\s!.。~]*",
    re.IGNORECASE,
)
CORRECTION = re.compile(
    r"^(?:不对|错了|有误|错误[,。]|搞反了|不应该这样|不是这样|不是这个(?:意思|,)|说反了|别瞎编|更正|纠正一下)"
    r"|我(?:要|让|请)你.{1,40}?(?:你却|你反而|你怎么)"
    r"|(?:我不是让你|我明明说|这不是我|这不符合|不是我要的|我(?:之前|刚才|已经)说过|我说过了)"
    r"|(?:不应该|不该|不能用|不要用).{1,48}?(?:应该|而要|改用)"
    r"|(?:你|您|刚才|刚刚|上面|前面|之前|上次|原来|此处|这|那[个段条次里项]|答案|结果|代码)"
    r".{0,32}?(?:弄错了?|搞错了?|写错了?|说错了?|看错了?|算错了?|做错了?|理解错了?|理解反了?|搞反了?|说反了?|误解了?|"
    r"(?<!报)错了|漏了|漏掉了?|遗漏了?|忽略了|忘(?:记)?了|没按|没理解|是错的|是错误的|不正确|"
    r"(?:有问题|不对)(?:啊|呀|哦|吧)?(?:[!。,\s]|$)|有误|不准确|不符合|没改|没有解决|仍然不行)"
    r"|(?:还是|仍然|依然|又)(?:不对|报错|有问题|没好|不行|失败|错了|没解决|没修好)"
    r"|(?:我要的|我说的|我的意思|我指的|我想要的)(?:是|不是)|不是.{1,48}?(?:而是|,\s*是)"
    r"|(?:应[该当]|应该要)是.{1,36}?(?:而不是|不是)"
    r"|\b(?:you(?:'ve| have)? (?:missed|forgot|misunderstood|ignored|got .{1,24} wrong)|"
    r"that(?:'s| is) not (?:what i|right)|i (?:meant|said|asked for)|"
    r"(?:that|this|it|you|your .{1,24}?)(?:'s|'re| is| was| are) (?:still )?(?:wrong|incorrect|inaccurate)|"
    r"still (?:fails|broken|doesn't work|not working)|it should (?:be|have been) .{1,35} instead of)\b"
    r"|^(?:no[,! .]|wrong\b|incorrect\b|correction:)",
    re.IGNORECASE,
)
# "Is this wrong?" asks for an evaluation. "This is wrong" is feedback.
INQUIRY = re.compile(
    r"^(?:请问|我想知道|帮我理解)?(?:怎么|如何|为什么|为何|哪里|哪儿|为啥|是不是|是否)"
    r"|是不是|有没有|是否|哪里有问题|哪儿有问题|哪里错了|哪里不对|错在哪"
    r"|^(?:please )?(?:explain|tell me|help me understand|why|what|how|is|are|where)\b",
    re.IGNORECASE,
)
LEARN = re.compile(
    r"为什么|为何|怎么(?:做|用|实现|理解|办|处理|才能|写|判断|解决|回事|区分|选|看|改|算|学|样|会|了)|"
    r"如何|什么意思|是什么|什么区别|什么原因|哪些|哪种|有何|区别在哪|原理是|请教|哪里有问题|哪里不对|错在哪|"
    r"(?:解释(?!器|型)|讲解|讲讲|说明一下|请说明|教我|科普|说说|分析一下原因|举例说明|告诉我)(?:一下|下)?|"
    r"\b(?:why|how (?:do|does|can|should|would|is|to|did|come)|what (?:is|are|does|if|causes)|"
    r"explain|teach me|walk me through|help me understand|tell me (?:how|why|what))\b",
    re.IGNORECASE,
)
ACTION = (
    r"写|重写|改|修改|更改|生成|做|创建|新建|删|移除|加|添|补|优化|调整|实现|开发|"
    r"跑|运行|执行|测试|部署|安装|发布|提交|推送|更新|重构|修|解决|整理|输出|导出|"
    r"找|查|检查|搜索|搜|分析|总结|翻译|设计|绘制|画|构建|搭建|给|列出|打开|关闭|重试|继续|"
    r"替换|换|移|合并|拆|打包|保存|完成|验证|转换|对比|审查|评审|取消|停止|提供|模拟|提取|复制|粘贴|下载|升级|清理|保留|读取|切换|重新|完善|配置|推荐|封装|保持|重做|去掉|迁移|传给|进行|查看|处理|恢复"
)
REQUEST = re.compile(
    r"^(?:请问|请|麻烦|能|能否|能不能|可以|可不可以|你|能帮忙|帮忙|帮我|帮|给我|为我|再|先|直接|把|来|尝试|需要你|一下|\s){0,8}"
    rf"(?:{ACTION})(?!什么|法|的|么|吗\?)"
    rf"|^(?:请|麻烦|帮忙)?(?:把|将|用|使用|根据|按照|基于|按|参考|利用|通过).{{1,100}}?(?:{ACTION})"
    r"|^(?:帮忙|帮我|请|麻烦)?(?:把|将).{1,64}?(?:调成|设为|设成|变成|放在|转成|放到)"
    r"|^(?:帮我|你?(?:能否|能不能|能|可以|可不可以)(?:请你)?(?:帮我|替我|为我|把|给我)|"
    r"麻烦你|请你|请把|我要你|给我|我(?:现在)?想(?:要|做|让|写|开发|创建|给|加|搭|用|把|实现|改)|"
    r"我希望|我需要|我要求|不要|别再|请勿|/\w)"
    r"|^(?:(?:can|could|would|will) you (?:please )?(?:help me )?|please |i (?:need|want) (?:you to )?|let's )?"
    r"(?:write|create|implement|make|generate|change|add|edit|update|delete|remove|refactor|fix|build|"
    r"design|test|run|install|deploy|commit|push|find|check|summarize|review|translate|continue|retry|"
    r"try again|do it|go ahead|keep going|give me|stop|don't|do not|use|replace|move|export|analyze)\b",
    re.IGNORECASE,
)
QUESTION = re.compile(
    r"\?|怎么|什么|是否|能否|有没有|可不可以|是不是|对不对|好不好|哪里|哪个|哪儿|多少|"
    r"谁|几种|何时|为啥|咋|[吗呢嘛][。!\s]*$|"
    r"^(?:what|when|where|who|which|whose|how|is|are|does|do|did|could|should|would|can|will|why)\b",
    re.IGNORECASE,
)


def prose(text: str) -> str:
    lines = []
    fence = context = None
    for line in unicodedata.normalize("NFKC", text[:32768]).splitlines():
        if context:
            if "</" + context in line.lower():
                context = None
            continue
        if fence:
            if line.lstrip().startswith(fence):
                fence = None
            continue
        tag = CONTEXT.match(line)
        if tag:
            if "</" + tag[1].lower() not in line.lower():
                context = tag[1].lower()
            continue
        block = FENCE.match(line)
        if block:
            if line.count(block[1]) == 1:
                fence = block[1]
            continue
        if not line.lstrip().startswith(">"):
            lines.append(INLINE.sub(" ", line))
    return " ".join(" ".join(lines).split()).replace("’", "'").strip(" *#")


def classify(prompt: str) -> str:
    text = prose(prompt)
    if not text or ACK.fullmatch(text):
        return "other"
    # Evaluate distinct clauses so "写一个函数，为什么要这样写？" can
    # register a learning question without treating polite requests as questions.
    clauses = [s.strip() for s in re.split(r"[。!?;]+", text) if s.strip()]
    if any(CORRECTION.search(s) and not INQUIRY.search(s) for s in clauses):
        return "correction"
    if LEARN.search(text) or INQUIRY.search(text):
        return "question"
    if REQUEST.match(text):
        return "task"
    if QUESTION.search(text):
        return "question"
    if any(REQUEST.match(s) for s in clauses):
        return "task"
    return "other"
