"""结构体（16 题）。"""

from ..models import q

QUESTIONS = [
    q(
        "对于以下结构定义，++p->str 中的 ++ 加在____。",
        ["指针 str 上", "指针 p 上", "str 指的内容上", "以上均不是"],
        "A",
        "-> 的优先级高于前缀 ++，因此 ++p->str 等价于 ++(p->str)，自增的是成员指针 str，而不是 p 或 *str。",
        code="""struct {
    int len;
    char *str;
} *p;""",
        source="浙江大学 · 往年试卷",
    ),
    q(
        "有如下定义，则以下各输入语句中错误的是：",
        ["scanf(\"%d\",&(*p).age);", "scanf(\"%c\",&std[0].gender);", "scanf(\"%c\",&(p->gender));", "scanf(\"%s\",&std.name);"],
        "D",
        "std.name 是二维数组名（char [3][10]），不能作为单个字符串的地址；应写 std[0].name 或 p->name，且 %s 接收数组名即可，不需要 &。",
        code="""struct Student{
    char name[10];
    int age;
    char gender;
} std[3], *p=std;""",
        source="青岛大学 · 周强",
    ),
    q(
        "下面定义结构变量的语句中错误的是（）。",
        [
            "struct student{ int num; char name[20]; } s;",
            "struct { int num; char name[20]; } s;",
            "struct student{ int num; char name[20]; }; struct student s;",
            "struct student{ int num; char name[20]; }; student s;",
        ],
        "D",
        "定义变量时结构体类型名要写完整为 struct student；student 不是 typedef 别名，不能单独作为类型名。",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "根据下面的定义，能打印出字母 M 的语句是（）。",
        [
            "printf(\"%c\", c[3].name);",
            "printf(\"%c\", c[3].name[1]);",
            "printf(\"%c\", c[2].name[0]);",
            "printf(\"%c\", c[2].name[1]);",
        ],
        "C",
        "c[2].name 初始化为 \"Mary\"，第一个字符 name[0] 就是 M；c[3] 是 Adam，c[3].name[1] 是 d。",
        code="""struct person{
    char name[10];
    int age;
} c[10] = { "John", 17, "Paul", 19, "Mary", 18, "Adam", 16 };""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "设有如下定义，则对 data 中的 a 成员的正确引用是（）。",
        ["(*p).data.a", "(*p).a", "p->data.a", "p.data.a"],
        "B",
        "p 是指向 data 的指针，(*p).a 与 p->a 等价；data 已经是结构变量，不能再写一次 data。",
        code="""struct sk{ int a; float b; } data, *p=&data;""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "对于以下定义，不正确的叙述是（ ）。",
        [
            "struct 是定义结构类型的关键字",
            "example 是结构类型名",
            "x、y、z 都是结构成员名",
            "struct ex 是结构类型名",
        ],
        "B",
        "example 是结构变量名；结构类型名是 struct ex。",
        code="""struct ex {
    int x;
    float y;
    char z;
} example;""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "当定义一个结构变量时，系统分配给它的内存空间大小是（ ）。",
        [
            "各成员所需内存量的总和",
            "结构中第一个成员所需内存量",
            "成员中占内存量最大者所需容量",
            "结构中最后一个成员所需内存量",
        ],
        "A",
        "结构变量至少要容纳全部成员，因此大小不小于各成员大小之和；实际编译时还可能因对齐产生填充字节。",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "如果结构变量 s 中的生日是“1984 年 11 月 11 日”，下列对其生日的正确赋值是（）。",
        [
            "year = 1984; month = 11; day = 11;",
            "birth.year = 1984; birth.month = 11; birth.day = 11;",
            "s.year = 1984; s.month = 11; s.day = 11;",
            "s.birth.year = 1984; s.birth.month = 11; s.birth.day=11;",
        ],
        "D",
        "birth 是 s 的成员，year/month/day 又是 birth 的成员，必须逐级用 . 访问：s.birth.year 等。",
        code="""struct student
{
    int no;
    char name[20];
    char sex;
    struct{
        int year;
        int month;
        int day;
    } birth;
};
struct student s;""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "若有下列定义，则以下不合法的表达式是（ ）。",
        ["(p++)->num", "p++", "(*p).num", "p = &stu.age"],
        "D",
        "stu 是数组，stu.age 这种写法本身不成立；若要取成员地址应写 &stu[0].age，且不能把 int* 赋给 struct student*。",
        code="""struct student{
    int num;
    int age;
};
struct student stu[3] = {{101, 20}, {102, 19}, {103, 20}}, *p = stu;""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "以下结构类型可用来构造链表的是（）。",
        [
            "struct aa{ int a; int * b; };",
            "struct bb{ int a; bb * b; };",
            "struct cc{ int * a; cc b; };",
            "struct dd{ int * a; aa b; };",
        ],
        "B",
        "链表结点需要能指向同类型结点的指针，B 的意图正确。严格按 C 语法应写成 struct bb *b；题面中的 bb *b 缺少 struct 关键字。C 直接包含自身对象不可能，A 的 int* 不能指向结点，D 引用了未定义的 aa。",
        note="题干 B 的写法严格来说应加 struct：struct bb { int a; struct bb *b; }; 这里按题意选择 B。",
        source="福州大学 · 王秀",
    ),
    q(
        "在一个单链表 head 中，若要在指针 p 所指结点后插入一个 q 指针所指结点，则执行（）。",
        [
            "p->next=q->next; q->next=p;",
            "q->next=p->next; p=q;",
            "p->next=q->next; p->next=q;",
            "q->next=p->next; p->next=q;",
        ],
        "D",
        "先把 q 的 next 接到 p 原来的后继，再让 p 的 next 指向 q，顺序不能颠倒，否则会丢失原后继。",
        source="济南大学 · 范玉玲",
    ),
    q(
        "以下程序的输出结果是（ ）。",
        ["12", "23", "14", "32"],
        "A",
        "h[0].p 和 h[1].p 都被赋值为 h，即指向 h[0]；因此 (h[0].p)->x=1，(h[1].p)->y=2，输出 12。",
        code="""#include <stdio.h>

struct HAR{
    int x, y;
    struct HAR *p;
} h[2];

int main(void)
{
    h[0].x = 1; h[0].y = 2;
    h[1].x = 3; h[1].y = 4;
    h[0].p = h[1].p = h;
    printf("%d%d\\n", (h[0].p)->x, (h[1].p)->y);
    return 0;
}""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "以下程序的输出结果是（ ）。",
        ["10", "20", "30", "40"],
        "D",
        "p->num=10；p->next 指向 q，q->next 指向 r，所以 q->next->num=r->num=30；10+30=40。",
        code="""#include <stdio.h>
#include <stdlib.h>

struct NODE{
    int num;
    struct NODE *next;
};

int main(void)
{
    struct NODE *p, *q, *r;
    p = (struct NODE*)malloc(sizeof(struct NODE));
    q = (struct NODE*)malloc(sizeof(struct NODE));
    r = (struct NODE*)malloc(sizeof(struct NODE));
    p->num = 10;
    q->num = 20;
    r->num = 30;
    p->next = q;
    q->next = r;
    printf("%d\\n", p->num + q->next->num);
    return 0;
}""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "以下程序段的功能是：输入一行字符，按输入的逆序建立一个链表。请选择正确语句填入横线。",
        ["top->link = p", "p->link = top", "top = p->link", "p = top->link"],
        "B",
        "每读入一个字符就新建结点 p，并把 p 插到当前表头 top 之前：p->link=top，然后 top=p，最终形成逆序链表。",
        code="""char c;
struct node{
    char info;
    struct node *link;
} *top, *p;

top = NULL;
while ( (c = getchar() ) != '\\n'){
    p = (struct node*) malloc(sizeof(struct node));
    p->info = c;
    _________ ;
    top = p;
}""",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "若已建立下面的链表结构，指针 p、q 分别指向图中所示结点，则不能将 q 所指结点插入到链表末尾的语句是（ ）。",
        [
            "q->next = NULL;\np = p->next;\np->next = q;",
            "p = p->next;\nq->next = p->next;\np->next = q;",
            "p = p->next;\nq->next = p;\np->next = q;",
            "p = (*p).next;\n(*q).next = (*p).next;\n(*p).next = q;",
        ],
        "C",
        "按常见图示，p 最初指向待插入位置之前的结点，q 是待插入结点。A、B、D 都把 q 接到 p 后（p 移到末尾时为表尾）；C 让 q 指向 p、又让 p 指向 q，会形成环，q 并未成为末尾结点。",
        note="原题配图未随文本提供；按此类题的常见图示：p 指向 q 之前的结点。",
        source="浙大城市学院 · 张泳",
    ),
    q(
        "设有如下定义的链表，则值为 7 的表达式是（ ）。",
        ["p->n", "(p->n)++", "++p->n", "p->next->n"],
        "D",
        "a[0]={5,&a[1]}，所以 p->n=5；p->next 指向 a[1]，p->next->n=7。B、C 还会修改 p->n。",
        code="""struct st{
    int n;
    struct st *next;
} a[3] = {5, &a[1], 7, &a[2], 9, NULL}, *p = &a;""",
        note="题干 *p=&a 的类型严格来说应为 struct st* p=a；本题按 p 指向 a[0] 作答。",
        source="浙大城市学院 · 张泳",
    ),
]
