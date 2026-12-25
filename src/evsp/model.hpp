#pragma once
#include "bounds.hpp"
#include <copt.h>
void check(int code){
    if(code){char msg[1024]={};COPT_GetRetcodeMsg(code,msg,1024);throw runtime_error(to_string(code)+" "+msg);}
}
using Row=vector<pair<int,double>>;
struct Matrix{
    DV cost,lo,up,rhs;
    vector<char> kind,sense;
    vector<Row> cols;
    int var(double ub,double c=0,char k='C',double lb=0){
        int i=countOf(cost);
        cols.emplace_back();cost.push_back(c);lo.push_back(lb);up.push_back(ub);kind.push_back(k);
        return i;
    }
    void row(const Row& values,double b,bool equal=false){
        for(auto [j,x]:values)if(x!=0)cols.at(j).emplace_back(countOf(rhs),x);
        rhs.push_back(b);sense.push_back(equal?COPT_EQUAL:COPT_LESS_EQUAL);
    }
    void load(copt_prob* solver) const{
        IV beg,cnt,ind;DV val;
        for(auto& c:cols){
            beg.push_back(countOf(ind));cnt.push_back(countOf(c));
            for(auto [i,x]:c){ind.push_back(i);val.push_back(x);}
        }
        beg.push_back(countOf(ind));
        check(COPT_LoadProb(solver,countOf(cost),countOf(rhs),COPT_MINIMIZE,0,
            cost.data(),beg.data(),cnt.data(),ind.data(),val.data(),kind.data(),lo.data(),up.data(),
            sense.data(),rhs.data(),nullptr,nullptr,nullptr));
    }
    void verify(const DV& x,double obj)const{
        DV lhs(rhs.size());
        for(int i=0;i<countOf(cost);i++){
            require(x[i]>=lo[i]-1e-5 && x[i]<=up[i]+1e-5,"variable tolerance");
            if(kind[i]!='C')require(abs(x[i]-round(x[i]))<=1.01e-5,"integrality");
            for(auto [j,c]:cols[i])lhs[j]+=c*x[i];
        }
        for(int i=0;i<countOf(rhs);i++){
            double diff=lhs[i]-rhs[i];
            require((sense[i]=='E'?abs(diff):diff)<=1e-4,"row residual "+to_string(i));
        }
        require(abs(inner_product(cost.begin(),cost.end(),x.begin(),0.)-obj)<1e-4,"cost mismatch");
    }
};
template<class T, class Fn> void arrayOut(ostream& o,const T& list,Fn print){
    o<<'[';bool comma=false;
    for(const auto& x:list){if(comma)o<<',';print(x);comma=true;}
    o<<']';
}
struct Form{
    const Day& d;
    string mode;
    set<Edge> built;
    Matrix m;
    map<Edge,int> road,arc,flow;
    IV bat,start,finish,returned,plug;
    vector<map<int,int>> slots,wireless;
    double upper;
    Form(const Day& in,string md,const set<Edge>& fixed,double cap,ostream& boundsOut)
        :d(in),mode(md),built(fixed),upper(cap){
        const auto& t=d.t;int N=countOf(t);
        start.assign(N,-1);finish.assign(N,-1);returned.assign(N,-1);
        slots.resize(N);wireless.resize(N);
        IV floor(d.n,d.minB);
        if(mode=="fixed")floor=floors(d,built,boundsOut);
        for(Edge e:d.links){
            int flag=int(built.count(e));
            road[e]=mode=="fixed"?m.var(flag,d.price.at(e),'B',flag):m.var(1,d.price.at(e),'B');
        }
        for(int r=0;r<d.n;r++)bat.push_back(m.var(d.maxB/step,step*d.bat*d.lines[r].fleet,'I',floor[r]/step));
        for(int i:d.first)start[i]=m.var(1,0,'B');
        for(int i:d.last)finish[i]=m.var(1,0,'B');
        double M=d.maxB*d.band;
        vector<IV> pred(N),succ(N);
        for(auto e:d.arcs){
            auto [i,j]=e;
            pred[j].push_back(i);succ[i].push_back(j);
            int x=arc[e]=m.var(1,0,'B'),f=flow[e]=m.var(M);
            m.row({{f,1},{x,-M}},0);
        }
        for(int i:d.last)returned[i]=m.var(M,d.night/d.eta);
        for(int r=0;r<d.n;r++){
            Row starts,charge;
            for(int i:d.first)if(t[i].r==r)starts.emplace_back(start[i],1);
            for(int i:d.last)if(t[i].r==r)charge.emplace_back(returned[i],1);
            m.row(starts,d.lines[r].fleet,true);
            charge.emplace_back(bat[r],-d.band*step*d.lines[r].fleet);m.row(charge,0);
        }
        map<Edge,Row> occupancy;
        vector<Edge> slotOrder;
        // Deficits are battery-side kWh below the maximum state of charge.
        for(int i=0;i<N;i++){
            int B=bat[t[i].r],s=t[i].start(),dep=t[i].dep();
            Row incoming,outgoing,initial,finalFlow;
            vector<Edge> ready;
            for(int h:pred[i]){
                ready.emplace_back(arc.at({h,i}),t[h].ready());
                initial.emplace_back(flow.at({h,i}),1);
            }
            if(start[i]>=0){
                ready.emplace_back(start[i],dep-5);initial.emplace_back(start[i],d.out.at(s));
            }
            int earliest=dep;
            for(auto [v,time]:ready){incoming.emplace_back(v,1);earliest=min(earliest,time);}
            m.row(incoming,1,true);
            for(int j:succ[i]){
                outgoing.emplace_back(arc.at({i,j}),1);finalFlow.emplace_back(flow.at({i,j}),1);
            }
            if(finish[i]>=0){
                int q=returned[i];outgoing.emplace_back(finish[i],1);
                m.row({{q,1},{finish[i],-M}},0);m.row({{q,1},{B,-step*d.band}},0);
                finalFlow.emplace_back(q,1);finalFlow.emplace_back(finish[i],-d.back.at(t[i].end()));
            }
            m.row(outgoing,1,true);
            initial.emplace_back(B,-step*d.band);m.row(initial,0);initial.pop_back();
            Row minutes;
            if(d.stations.count(s))for(int k=max(earliest,dep-windowMin);k<dep;k++){
                int v=slots[i][k]=m.var(1,0,'B');
                Edge key={s,k};
                if(!occupancy.count(key))slotOrder.push_back(key);
                occupancy[key].emplace_back(v,1);
                Row unavailable={{v,1}};
                for(auto [j,a]:ready)if(a>k)unavailable.emplace_back(j,1);
                if(unavailable.size()>1)m.row(unavailable,1);
                minutes.emplace_back(v,-d.rate);
            }
            int q=m.var(d.rate*countOf(minutes),d.day);plug.push_back(q);
            minutes.emplace_back(q,1);m.row(minutes,0);
            int state=m.var(M);
            initial.emplace_back(q,-d.eta);initial.emplace_back(state,-1);m.row(initial,0,true);
            double distance=0;
            for(int k=0;k<countOf(t[i].s)-1;k++){
                Edge e=t[i].edge(k);
                if(!road.count(e)){distance+=d.km.at(e);continue;}
                if(distance>0)m.row({{state,1},{B,-step*d.band}},-d.perkm*distance);
                double rate=d.wrate*t[i].minutes(k);
                int power=wireless[i][k]=m.var(rate,d.day);
                m.row({{power,1},{road.at(e),-rate}},0);
                int after=m.var(M);
                m.row({{after,1},{state,-1},{power,d.eff}},d.perkm*(distance+d.km.at(e)),true);
                m.row({{after,1},{B,-step*d.band}},0);
                state=after;distance=0;
            }
            finalFlow.emplace_back(state,-1);m.row(finalFlow,d.perkm*distance,true);
            m.row({{state,1},{B,-step*d.band}},-d.perkm*distance);
        }
        for(Edge key:slotOrder)if(countOf(occupancy.at(key))>C)m.row(occupancy.at(key),C);
        if(mode!="ea"){
            // A verified EA plan is feasible here. Only the scalar cost is supplied.
            Row costRow;
            for(int i=0;i<countOf(m.cost);i++)if(m.cost[i]!=0)costRow.emplace_back(i,m.cost[i]);
            m.row(costRow,upper);
        }
    }
    void metadata(ostream& out)const{
        out<<setprecision(17)<<"\"network\":"<<d.n<<",\"F\":"<<d.F<<",\"C\":"<<C
           <<",\"mode\":\""<<mode<<"\",\"scenario\":\"base\",\"battery_step\":"<<step
           <<",\"threads\":"<<threads<<",\"seconds\":"<<limitSec<<",\"target_gap\":"<<gap
           <<(gap==0?",\"target_abs_gap\":0":"")
           <<",\"mip_start\":false,\"cost_cap\":";
        if(mode=="ea")out<<"null";else out<<upper;
        out<<",\"trips\":"<<d.t.size()<<",\"arcs\":"<<arc.size()<<",\"variables\":"<<m.cost.size()
           <<",\"constraints\":"<<m.rhs.size()<<",\"binaries\":"<<count(m.kind.begin(),m.kind.end(),'B')
           <<",\"routes\":";
        arrayOut(out,d.lines,[&](const Route& r){out<<quoted(r.name);});
        auto emit=[&](Edge e){out<<'['<<e.first<<','<<e.second<<']';};
        out<<",\"candidates\":";arrayOut(out,d.links,emit);
        out<<",\"fixed_facilities\":";
        if(mode=="fixed")arrayOut(out,built,emit);else out<<"null";
    }
    void exportPlan(ostream& o,const DV& x)const{
        vector<Edge> selected;
        for(auto e:d.links)if(x[road.at(e)]>.5)selected.push_back(e);
        o<<",\"facilities\":";
        arrayOut(o,selected,[&](Edge e){o<<'['<<e.first<<','<<e.second<<']';});
        o<<",\"batteries\":{";
        for(int r=0;r<d.n;r++){if(r)o<<',';o<<quoted(d.lines[r].name)<<':'<<step*lround(x[bat[r]]);}
        IV nxt(d.t.size(),-1),starts;
        for(auto [ij,v]:arc)if(x[v]>.5)nxt[ij.first]=ij.second;
        for(int i:d.first)if(x[start[i]]>.5)starts.push_back(i);
        o<<"},\"duties\":";
        arrayOut(o,starts,[&](int i){
            IV c;
            for(int j=i;j!=-1;j=nxt[j])c.push_back(j);
            o<<"{\"route\":"<<quoted(d.lines[d.t[i].r].name)<<",\"trips\":";
            arrayOut(o,c,[&](int j){o<<j;});
            o<<",\"night\":"<<max(0.,x.at(returned[c.back()]))/d.eta<<'}';
        });
        o<<",\"charging\":{";
        for(int i=0;i<countOf(d.t);i++){
            if(i)o<<',';
            o<<quoted(to_string(i))<<":{\"plug\":"<<max(0.,x[plug[i]])<<",\"slots\":";
            IV at;
            for(auto [k,v]:slots[i])if(x[v]>.5)at.push_back(k);
            arrayOut(o,at,[&](int k){o<<k;});
            o<<",\"dwc\":{";
            bool comma=false;
            for(auto [k,v]:wireless[i])if(x[v]>1e-9){
                if(comma)o<<',';
                o<<quoted(to_string(k))<<':'<<x[v];comma=true;
            }
            o<<"}}";
        }
        o<<'}';
    }
};
