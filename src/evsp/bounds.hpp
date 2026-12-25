#pragma once
#include "day.hpp"
// Hungarian algorithm. Costs are negative plug energy, absent edges have large cost.
double bestPlug(const vector<DV>& cost){
    int n=countOf(cost);
    DV u(n+1),v(n+1);
    IV p(n+1),way(n+1);
    for(int i=1;i<=n;++i){
        p[0]=i;
        int j0=0;
        DV dist(n+1,1e30);vector<bool> seen(n+1);
        do{
            seen[j0]=true;
            int row=p[j0],j1=0;double delta=1e30;
            for(int j=1;j<=n;j++)if(!seen[j]){
                double cur=cost[row-1][j-1]-u[row]-v[j];
                if(cur<dist[j]){dist[j]=cur;way[j]=j0;}
                if(dist[j]<delta){delta=dist[j];j1=j;}
            }
            for(int j=0;j<=n;j++){
                if(seen[j]){u[p[j]]+=delta;v[j]-=delta;}
                else dist[j]-=delta;
            }
            j0=j1;
        }while(p[j0]);
        do{int prev=way[j0];p[j0]=p[prev];j0=prev;}while(j0);
    }
    double energy=0;
    for(int j=1;j<=n;j++){
        const double x=cost[p[j]-1][j-1];
        require(x<=0,"invalid matching");energy-=x;
    }
    return energy;
}
// Only for fixed roads. Relax plug competition and predecessor choices.
// These are necessary battery tests, never operating incumbents.
IV floors(const Day& d,const set<Edge>& built,ostream& report){
    IV floor(d.n,d.minB);
    auto& t=d.t;
    vector<IV> pred(t.size());
    for(auto [i,j]:d.arcs)pred[j].push_back(i);
    auto supply=[&](int i,int k){return built.count(t[i].edge(k))?d.eff*d.wrate*t[i].minutes(k):0.;};
    auto allowance=[&](int i,int j){
        return d.stations.count(t[j].start())?d.eta*d.rate*min(windowMin,t[j].dep()-t[i].ready()):0.;
    };
    DV deficit(t.size());IV index(t.size(),-1);
    report<<"route,energy,max_plug,max_dwc,average,direction,prefix,min_battery\n";
    for(int r=0;r<d.n;r++){
        const auto& line=d.lines[r];
        IV trips=line.trips;
        sort(trips.begin(),trips.end(),[&](int i,int j){return t[i].dep()<t[j].dep();});
        int a=countOf(trips),n=line.fleet;
        vector<DV> matrix(a+n,DV(a+n,1e9));
        map<int,int> next,total;
        map<int,double> cheapest;
        double E=0,W=0,peak=0;
        for(auto [s,h]:line.starts)E+=h*d.out.at(s);
        for(auto [s,h]:line.ends)E+=h*d.back.at(s);
        for(int j=0;j<a;j++){
            int i=trips[j],s=t[i].start();index[i]=j;
            bool plug=d.stations.count(s)!=0;
            double x=1e20;
            if(d.first.count(i)){
                double firstPlug=plug?min(d.out.at(s),5*d.eta*d.rate):0;
                x=d.out.at(s)-firstPlug;
                for(int k=a;k<a+n;k++)matrix[k][j]=-firstPlug;
            }
            if(d.last.count(i))for(int k=a;k<a+n;k++)matrix[j][k]=0;
            for(int from:pred[i]){
                double z=allowance(from,i);
                matrix.at(index[from])[j]=-z;
                x=min(x,deficit[from]-z);
            }
            x=max(0.,x);
            double net=0;
            for(int k=0;k<countOf(t[i].s)-1;k++){
                double travel=d.perkm*d.km.at(t[i].edge(k)),w=supply(i,k);
                E+=travel;W+=w;net+=travel-w;x=max(0.,x+travel-w);
            }
            deficit[i]=x;peak=max(peak,x);
            total[s]++;
            require(next.emplace(s,t[i].end()).first->second==t[i].end(),"alternation");
            if(!cheapest.count(s)||cheapest.at(s)>net)cheapest[s]=net;
        }
        double plug=bestPlug(matrix),avg=(E-W-plug)/n;
        map<int,double> lo,hi;
        for(auto [s,k]:total)lo[s]=hi[s]=1e20;
        for(auto [s,buses]:line.starts){
            int at=s;map<int,int> visits;
            double x=d.out.at(s),maximum=x;
            for(int k=0;k<a;k++){
                if(++visits[at]>total.at(at))break;
                if(d.stations.count(at))x=max(0.,x-(k?windowMin:5)*d.rate*d.eta);
                x=max(0.,x+cheapest.at(at));maximum=max(maximum,x);
                at=next.at(at);
                if(line.ends.count(at)){
                    double needed=max(maximum,x+d.back.at(at));
                    for(auto [w,num]:total){
                        if(visits[w]*n<=num)lo[w]=min(lo[w],needed);
                        if(visits[w]*n>=num)hi[w]=min(hi[w],needed);
                    }
                }
            }
        }
        double direction=0;
        for(auto [s,num]:total)direction=max({direction,lo[s],hi[s]});
        double bound=max({avg,direction,peak});
        require(bound<=d.maxB*d.band+1e-7,"invalid battery floor");
        floor[r]=max(d.minB,step*int(ceil((bound-1e-7)/(step*d.band))));
        report<<line.name<<','<<E<<','<<plug<<','<<W<<','<<avg<<','<<direction<<','<<peak<<','<<floor[r]<<'\n';
    }
    return floor;
}
