分[31]。

在这篇文章中，我们进行了如下的规定：大写的黑体字母代表矩阵，标在上方的t标志着矩阵的转置，而小写的黑体字符代表向量。假设我们有n个随机变量$\mathbf{x}_{1},\mathbf{x}_{2},\cdots,\mathbf{x}_{n}$ ，但是对这n个变量的计算是相当繁琐的。所以我们需要通过线性变换将这些变量的数目减少到 $m(m< n)$ ，来达到数据维数降低的目的。同时，变换后的变量$\mathrm{Z}_{1},\mathrm{Z}_{2},\cdots,\mathrm{Z}_{m}$ 我们称之为原始变量$\scriptstyle\mathrm{x}_{1},\scriptstyle\mathrm{x}_{2},\scriptstyle\cdots,\scriptstyle\mathrm{x}_{n}$ 的第一，第二··第m 主成分，并且任意两个变量相互之间是不相关的：

$$z_{i}=\sum_{j=1}^{n}w_{ij}x_{j},\quad i=1,\cdots,m,j=1,\cdots,n $$

其中，系数文$w_{i j}$ 可由条件$w_{1j}^{2}+w_{2j}^{2}+\cdots+w_{mj}^{2}=1,\;(j=1,2,\cdots,n)$ 来确定。而m大小仅为原始数据量n的10%，甚至1%。另外，这些新的变量还要尽可能多的保留原始数据的信息。因此，“数据信息的保留”需要我们准确的定义。而应用最广泛的定义就是判定我们在用$z_{i}$ 重建原始数据时得到的协方差。协方差越大，包含的信息就越多。下面我们就具体讨论m的取值问题。



### 3.3 主成分个数的确定

首先，原始矩阵的相关系数矩阵$\mathrm{R}=(r_{ij}),\;(i,j=1,2,\cdots,n)$ ，而系数可由下面的公式得到：

$$r_{ij}=\frac{\sum_{k=1}^{n}(x_{ki}-\overline{x}_i)(x_{kj}-\overline{x}_j)}{\sqrt{\sum_{k=1}^{n}(x_{ki}-\overline{x}_i)^2\sum_{k=1}^{n}(x_{kj}-\overline{x}_j)^2}}$$

通过式子（3.2)，我们就可以计算得到原始矩阵的相关系数矩阵。接着，利用 Jacobi 法求出特征方程$\left|\lambda\mathrm{I}-\mathrm{R}\right|=0$ 的特征值，并且将特征值按照降序的顺序排列$\lambda_{1}\geq\lambda_{2}\geq\cdots\geq\lambda_{n}\geq0$ 。然后，再分别求出对应于每一个特征值$\lambda_{i}$ ,$(i=1,2,\cdots,n)$ 的特征向量$e_{i}$ ,$(i=1,2,\cdots,n)$ 。其中，$\left\|e_{i}\right\|=1$ ，即$\sum_{j=1}^{n}e_{i j}^{2}=1$ ，式中$e_{_{i j}}$ 表示的是向量$e_{i}$ 的