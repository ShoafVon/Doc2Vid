<!-- Sample Markdown for testing Doc2Vid pipeline -->

# Python 基础入门

## 什么是 Python

Python 是一种高级编程语言，以其简洁易读的语法而闻名。它支持多种编程范式，包括面向对象、函数式和过程式编程。

### Python 的特点

- 简洁易读的语法
- 丰富的标准库
- 跨平台支持
- 庞大的第三方生态系统

## 变量与数据类型

在 Python 中，变量不需要声明类型，解释器会自动推断。

```python
# 基本数据类型
name = "Python"       # 字符串 (str)
version = 3.11        # 浮点数 (float)
is_awesome = True     # 布尔值 (bool)
features = ["简洁", "强大"]  # 列表 (list)
```

### 字符串操作

Python 提供了丰富的字符串操作方法。

```python
text = "Hello, Python!"

# 大小写转换
print(text.upper())    # HELLO, PYTHON!
print(text.lower())    # hello, python!

# 字符串切片
print(text[0:5])       # Hello
print(text[-6:])       # Python!
```

## 函数

函数是组织代码的基本单元。

### 定义函数

```python
def greet(name: str, greeting: str = "Hello") -> str:
    """向用户问好。"""
    return f"{greeting}, {name}!"

# 调用函数
print(greet("World"))
print(greet("Alice", "Hi"))
```

### Lambda 表达式

```python
# 简单的匿名函数
square = lambda x: x ** 2
print(square(5))  # 25

# 在 map 中使用
numbers = [1, 2, 3, 4]
squared = list(map(lambda x: x ** 2, numbers))
print(squared)  # [1, 4, 9, 16]
```

## 类与对象

Python 支持面向对象编程。

```python
class Dog:
    def __init__(self, name: str, breed: str):
        self.name = name
        self.breed = breed

    def bark(self) -> str:
        return f"{self.name} says woof!"

# 创建实例
dog = Dog("Buddy", "Golden Retriever")
print(dog.bark())
```

## 数学公式

Python 中的列表长度公式：

$$L(n) = \sum_{i=1}^{n} a_i$$

内联公式：斐波那契数列 $F(n) = F(n-1) + F(n-2)$。
