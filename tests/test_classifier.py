import unittest

from askmirror.classifier import classify


class Intents(unittest.TestCase):
    def check_cases(self, expected, cases):
        for prompt in cases:
            with self.subTest(prompt=prompt):
                self.assertEqual(classify(prompt), expected)

    def test_questions(self):
        self.check_cases(
            "question",
            [
                "这个项目怎么实现",
                "怎么回事？",
                "为什么要用缓存？",
                "Redis 和 SQLite 有什么区别",
                "怎么用？为什么？",
                "可以解释一下递归吗",
                "你觉得这个方案靠谱吗？",
                "这段代码为什么会报错？",
                "如何修改配置？",
                "我想开发一个插件，该怎么做",
                "这段代码有问题吗？",
                "能帮我理解一下为什么会死锁吗？",
                "教我写单测",
                "How can I make this faster?",
                "What is a mutex",
                "Please explain the trade-offs",
                "Could you walk me through that?",
                "Should I refactor this?",
                "请说明这个函数的作用",
                "我怎么判断输出是否正确",
                "解释这一步",
            ],
        )

    def test_corrections(self):
        self.check_cases(
            "correction",
            [
                "这个答案错了",
                "你理解错了，我让你写测试",
                "不对，应该是 2",
                "这不对啊",
                "你错了",
                "你忘记了我前面说过的条件",
                "你这里漏了边界情况。请修复。",
                "你说反了",
                "我说的是 SQLite，不是 Redis",
                "结果还是不对，请重算",
                "不是 Python，而是 Go",
                "我不是让你删除它",
                "不是这个意思",
                "你这段代码有问题",
                "不应该用 X，应该用 Y",
                "这个方案不符合需求",
                "这里算错了！为什么呢？",
                "这不是我要的",
                "这个结论是错的",
                "No, I meant Python.",
                "You're wrong",
                "You missed the last case. Fix it.",
                "That's not what I asked for",
                "This still fails",
                "You misunderstood the request",
            ],
        )

    def test_requests(self):
        self.check_cases(
            "task",
            [
                "请写一份说明文档",
                "帮我改成蓝色",
                "能帮我把这个函数重构一下吗？",
                "可以帮我加个测试吗",
                "帮我部署一下？",
                "运行所有测试",
                "继续",
                "修复这个 bug",
                "麻烦你新建一个文件",
                "帮我修复这个报错",
                "把登录页做成深色",
                "我需要一个博客",
                "不要改动配置",
                "帮我统计有多少条消息",
                "/deploy staging",
                "生成一个 Python 项目",
                "Can you write a test?",
                "Could you please fix the bug?",
                "Refactor this",
                "Please create a CLI",
                "Run the tests",
                "Keep going",
                "I need you to update it",
            ],
        )

    def test_other(self):
        self.check_cases(
            "other",
            [
                "",
                "  ",
                "好的。",
                "谢谢！",
                "知道了",
                "嗯",
                "OK!",
                "Thanks!",
                "👍",
                "context only",
                "https://example.org/path?a=1",
                "这是一段背景资料",
            ],
        )

    def test_distinguish_evaluation_from_correction(self):
        self.check_cases(
            "question",
            [
                "这段代码是不是有问题？",
                "如何判断代码有问题？",
                "哪里错了？",
                "为什么我做错了？",
                "可以帮我看看这段代码哪里有问题吗？",
                "Please explain why this is wrong",
            ],
        )
        self.check_cases(
            "correction",
            [
                "你给出的方案是错误的",
                "我让你用 TypeScript，你却用了JS",
                "不是这个，换一个",
                "你看错了，这里是联合索引。请重新分析。",
            ],
        )
        self.check_cases(
            "task",
            [
                "用 Python 写一个爬虫",
                "帮忙把页面改成蓝色",
                "请用 Python 生成这个项目",
                "我现在想开发一个插件",
                "请基于以上内容帮我生成文档",
                "请把这个函数封装成一个类",
            ],
        )

    def test_injected_context_does_not_overrule_user(self):
        self.check_cases(
            "task",
            [
                "> 你错了\n帮我改成中文",
                "~~~python\n# 为什么要这样？\n~~~\n请更新代码",
                '<pasted_content id="4">\n你错了\n</pasted_content id="4">\n帮我整理',
                "<ide_selection>\n为什么？\n</ide_selection>\n继续",
                "修改 `why?` 变量",
            ],
        )
