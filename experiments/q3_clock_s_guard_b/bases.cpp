// Candidate dual bases only. All objective bounds and exclusion tests are computed
// by the original Python verifier. Failure to find a basis cannot certify a cell.
#include <algorithm>
#include <array>
#include <vector>
#include <cmath>
#include <map>
#include <utility>
using Point=std::array<double,3>;
struct Vertex{Point x; std::vector<int> ids;};
using Vertices=std::vector<Vertex>;
static double dot(const Point&v,const double*n) {
    return v[0]*n[0]+v[1]*n[1]+v[2]*n[2];
}
static double det(const double*a,const double*b,const double*c){
    return std::abs(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]));
}
static void basis(const Vertices& vs,const double*n,const double*dir,unsigned char*out){
    size_t best=0; double high=dot(vs[0].x,dir);
    for(size_t i=1;i<vs.size();++i){double p=dot(vs[i].x,dir);if(p>high){best=i;high=p;}}
    auto &a=vs[best].ids;
    out[0]=0; out[1]=1; out[2]=2;
    double m=0.;
    for(size_t i=0;i<a.size();++i) for(size_t j=i+1;j<a.size();++j) for(size_t k=j+1;k<a.size();++k) {
        double z=det(n+3*a[i],n+3*a[j],n+3*a[k]);
        if(z>=1e-7 && z>m){m=z;out[0]=a[i];out[1]=a[j];out[2]=a[k];}
    }
}
extern "C" int propose_bases(const double*n,const double*b,int m,const double*obj,int count,unsigned char*out) {
 try {
    if(!n||!b||!obj||!out||m<22||m>=256||count<=0)return -2;
    Vertices vs;
    for(int i=0;i<8;++i){Vertex v;
      for(int j=0;j<3;++j){int bit=(i>>(2-j))&1;v.ids.push_back(j+3*bit);v.x[j]=bit?-b[j+3]:b[j];}
      std::sort(v.ids.begin(),v.ids.end());vs.push_back(v);}
    for(int row=6;row<m;++row){
        if(vs.size()>1024 || vs.empty())return -2;
        std::vector<double>d;int keep=0;
        for(auto& v:vs){double x=dot(v.x,n+3*row)-b[row];if(!std::isfinite(x))return -2;d.push_back(x);if(x<=0)++keep;}
        if(keep==(int)vs.size())continue;
        if(keep==0){
            double dir[3]={-n[3*row],-n[3*row+1],-n[3*row+2]};
            basis(vs,n,dir,out);return row;
        }
        Vertices next;
        std::map<std::pair<int,int>,std::vector<int>> edge;
        for(size_t i=0;i<vs.size();++i){
          if(d[i]<=0)next.push_back(vs[i]);
          auto &a=vs[i].ids;
          for(size_t j=0;j<a.size();++j)for(size_t k=j+1;k<a.size();++k)edge[{a[j],a[k]}].push_back(i);
        }
        for(auto &e:edge){
          auto& a=e.second;if(a.size()!=2)continue;
          int i=a[0],j=a[1];if((d[i]<=0)==(d[j]<=0))continue;
          double frac=d[i]/(d[i]-d[j]);Vertex v;
          for(int k=0;k<3;++k)v.x[k]=vs[i].x[k]+frac*(vs[j].x[k]-vs[i].x[k]);
          v.ids={e.first.first,e.first.second,row};bool merged=false;
          for(auto& u:next){
            double err=0.;for(int k=0;k<3;++k)err=std::max(err,std::abs(v.x[k]-u.x[k]));
            if(err<1e-11){
                auto& a=u.ids;a.insert(a.end(),v.ids.begin(),v.ids.end());
                std::sort(a.begin(),a.end());a.erase(std::unique(a.begin(),a.end()),a.end());
                merged=true;break;
            }
          }
          if(!merged)next.push_back(v);
        }
        vs.swap(next);
    }
    if(vs.empty())return -2;
    for(int j=0;j<count;++j)basis(vs,n,obj+3*j,out+3*j);
    return -1;
 }catch(...){return -2;}
}
