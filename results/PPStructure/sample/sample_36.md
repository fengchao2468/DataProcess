<div style="text-align: center;"><img src="../../imgs/img_in_image_box_163_174_926_818.jpg" alt="Image" width="67%" /></div>


<div style="text-align: center;">图3.2从原始数据到第一主成分数据</div>


### 3.4 特征值的分解

采集到的样品数据可以用一个$\mathrm{{\sf{m}}^{*}{\sf{n}}}$ 的矩阵来表示：

$$\mathbf{X}=(x_1,x_2,\cdots,x_m)^t=\left[\begin{aligned}&x_{11}x_{12}\cdots x_{1n}\\ &x_{21}x_{22}\cdots x_{2n}\\ &\vdots\quad\vdots\quad\vdots\\ &x_{m1}x_{m2}\cdots x_{mn}\end{aligned}\right]$$

其中，m代表了数据集中采集的样品数据的数量，n代表了每个样品数据在坐标轴（可以是样品数据变化的任何轴）上的数据点的个数。通过利用奇异值分解，数据矩阵X可以用三个举证U，A和V的乘积和一个剩余矩阵E来表示。

$$\mathbf{X}=\mathbf{U}\mathbf{\Lambda}\mathbf{V}^{t}+\mathbf{E}$$

U是所谓的$\mathfrak{m}^{*}\mathfrak{r}$ 的左奇异矩阵，它包含了矩阵$\mathrm{X X}^{r}$ 的前r个特征向量：V是