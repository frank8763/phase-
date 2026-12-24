# 动态窄通道中阿克曼车辆的分段重规划与目标停稳

公式编号与本册一致。公式采用 LaTeX 语法，使用 amsmath 和 amssymb。

## 式（1）

$$
B(p,\psi)=p+R(\psi)\big([-0.44,0.44]\times[-0.375,0.375]\big).
$$



## 式（2）

$$
0.005\le v\le0.10,\quad |u|\le1,\quad \kappa=u/1.32,\quad \omega=v\kappa,\quad \delta=\arctan(L\kappa).
$$



## 式（3）

$$
o(t)=c_a+Ae\sin(\Omega t+\phi),\qquad \dot o(t)=A\Omega e\cos(\Omega t+\phi).
$$



## 式（4）

$$
d=\lVert p_K-p_g\rVert_2,\quad \epsilon=|\operatorname{wrap}(\psi_K-\psi_g)|.
$$



## 式（5）

$$
Y=\mathbf1\{d\le0.45,\ \epsilon\le0.15,\ \lVert v_K\rVert_2\le0.03,\ c\ge0.15,\ B_v=0\}.
$$



## 式（6）

$$
\mathcal F_t=\{u\in\mathcal C_t:A_t(u)=1,\ \Delta d_t(u)\ge0.005\ \mathrm{m}\}.
$$



## 式（7）

$$
E_t=\mathbf1\{H_t=1,\ |\mathcal C_t|>0,\ |\mathcal F_t|=0\},\qquad E=\max_t E_t.
$$



## 式（8）

$$
z_j=(\rho_j,u_{j1},\dots,u_{j4}),\quad v_j=0.10\rho_j,\quad\Delta\psi=\Delta s\,u_{ji}/1.32.
$$



## 式（9）

$$
p_{r,k+1}=p_{r,k}+\Delta s\,[\cos(\psi_k+\Delta\psi/2),\sin(\psi_k+\Delta\psi/2)]^\top.
$$



## 式（10）

$$
\min_{z_{\min}\le z\le z_{\max}}\tfrac12\|r(z)\|_2^2,\quad r=\operatorname{col}(W_e e,0.065\nabla u,0.022u,0.035\nabla\rho,r_s,r_o,r_p).
$$



## 式（11）

$$
r_{\rm out}=\big(8[d_x-0.965]_{-},\ 2.2(\rho_x-0.998),\ 1.05(y_x-y_g),\ 0.95e_x\big)^\top.
$$



## 式（12）

$$
\widetilde U=U\mathbin{\Vert}0^H,\qquad g_k=\min(d_{s,k},d_{o,k})-F,\quad F=0.2435342102\ \mathrm{m}.
$$



## 式（13）

$$
G_m=\min_{0\le k\le n}g_k,\qquad G_b=\min_{n\le k\le n+H}g_k.
$$



## 式（14）

$$
\Delta d=\lVert p_0-p_g\rVert_2-\lVert\hat p_{n+H}-p_g\rVert_2\ge0.005\ \mathrm{m}.
$$



## 式（15）

$$
r=\sqrt{0.44^2+0.375^2},\quad b_k=\|\delta p_k\|_2+2r\sin(|\delta\psi_k|/2).
$$



## 式（16）

$$
c_k^{\mathrm{act}}\ge F-b_k,\quad \max_k b_k\le F-0.15\ \Longrightarrow\ \min_k c_k^{\mathrm{act}}\ge0.15.
$$



## 式（17）

$$
c_j=\sum_{a\in\{A,B\}}(Y^R_{ja}-Y^S_{ja}),\quad \widehat\Delta=\frac{\sum_j c_j}{2M},\quad p=\frac{\#\{\sigma\in\{-1,1\}^M:|\sum_j\sigma_j c_j|\ge|\sum_j c_j|\}}{2^M}.
$$



## 式（18）

$$
(p_k-o_k)^\top f\ge0.44|\cos e_k|+0.375|\sin e_k|+F+0.142,\quad e_k=\psi_k-\psi_g.
$$



## 式（19）

$$
d+g<2\,200,\qquad t+d+g+n+2\,200\le30\,400,\qquad T_r\le0.01g.
$$



## 式（A1）

$$
s_o(t)=c_0+a\cos(\Omega t)+b\sin(\Omega t),\qquad a^2+b^2\le0.70^2.
$$



## 式（A2）

$$
q(t)=(1,\cos\Omega_jt,\sin\Omega_jt)^\top,\qquad r=q-A^\top\lambda,\quad\lambda\ge0.
$$



## 式（A3）

$$
q^\top z\le\lambda^\top b_0+r^\top z_0+|r|^\top R_0,\qquad |z-z_0|\le R_0.
$$



## 式（A4）

$$
w_i=(0.045+h_i-l_i)^{-1},\quad W=\operatorname{diag}(w_i),\quad D=\operatorname{diag}(100,0.8,0.8).
$$



## 式（A5）

$$
\hat z=(Q^\top W^2 Q+D)^{-1}Q^\top W^2 y,\qquad Q_{i,:}=q(t_i)^\top.
$$



## 式（A6）

$$
o(\tau)=-\sigma(\hat s(\tau)-\hat c),\quad b_\ell=\min(0.56,\operatorname{clip}(0.86-o(\tau_b),0.345,0.54)+\delta_b).
$$



## 式（A7）

$$
y_\star=\hat c+\sigma b_\ell,\quad \tau_b=T_1+10.50\ \mathrm{s},\quad \tau_o=T_1+10.45\ \mathrm{s}.
$$



## 式（A8）

$$
h=\operatorname{clip}((o-0.41)/0.15,0,1),\qquad \Delta b_{\mathrm{in}}=0.076h,\quad\Delta|\psi_{\mathrm{in}}|=0.084h.
$$



## 式（A9）

$$
r_s=9[m_s-\mu_s]_{-},\qquad r_o=9[m_o-\mu_o]_{-},\qquad W_e=\operatorname{diag}(2.9,2.9,5.1).
$$



## 式（A10）

$$
r_{\mathrm{lane},k}=\big(0.78(y_k-y_\star)e^{-(\ell_k/0.57)^2},\ 0.45\sin(e_k)e^{-(\ell_k/0.71)^2}\big)^\top.
$$



## 式（A11）

$$
(s_0^*,b_0^*)=\begin{cases}(1.050,0.245),&i<6,\\(1.008,0.327),&i\ge6.\end{cases}
$$



## 式（A12）

$$
s^*=s_0^*-0.025h,\quad y^*=\hat c+\sigma(b_0^*+0.076h),\quad \theta^*=\chi(0.24+0.084h).
$$



## 式（A13）

$$
r_{\mathrm{in}}=\begin{pmatrix}6(s_1-s^*)\\10[s_1-0.975]_-\\(2.8+0.75h)(\theta_1-\theta^*)\\(3.2+1.15h)(y_1-y^*)\end{pmatrix}.
$$



## 式（A14）

$$
S_{\mathrm{in}}=4|s_1-1.03|+1.5|l|+0.32|\theta_1|-3.1o+2.1[-m]_++0.18D+0.002C.
$$



## 式（A15）

$$
S_{\mathrm{cross}}=D+0.50|y_x-y_g|+0.22|e_x|+0.006C-2\min(0.07,m).
$$



## 式（A16）

$$
L_{\mathrm{in}}=|\theta|+3|s_1-1.05|-2\min(0.08,g).
$$



## 式（A17）

$$
L_{\mathrm{cross}}=0.34|y_x-y_g|+0.21|\theta|-1.8\min(0.10,g)+0.006k.
$$



## 式（A18）

$$
\theta_a=-\arctan(y/1.30),\quad L_a=|y|+0.39|\theta-\theta_a|+0.09|\theta|
$$



## 式（A19）

$$
L_{\mathrm{turn}}=L_a+2.6[0.115-g_s]_++0.85[0.016-g_o]_+.
$$



## 式（G1）

$$
M_{ij}=\min_{k\in I}\left[\operatorname{dist}\!\left(B(\hat p^{\,i}_k,\hat\psi^{\,i}_k),\mathcal O^{\,j}_k\right)-\eta_o-F\right],\quad i,j\in\{0,1\}.
$$



