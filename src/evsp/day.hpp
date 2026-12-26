#pragma once
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using Edge=pair<int,int>;
using IV=vector<int>;
using DV=vector<double>;
using Table=vector<vector<string>>;
constexpr int C=4, waitMin=5, windowMin=10, step=50, threads=12;
constexpr double limitSec=7200;
#ifdef EVSP_ZERO_GAP
constexpr double gap=0;
#else
constexpr double gap=0.01;
#endif
void require(bool ok, const string& message){ if(!ok)throw runtime_error(message); }
template<class T> int countOf(const T& items){return static_cast<int>(items.size());}
Table readRows(const string& path){
    ifstream input(path);
    require(input.good(),"Cannot open "+path);
    Table res; string line;
    while(getline(input,line)){
        if(line.compare(0,3,"\xef\xbb\xbf")==0)line.erase(0,3);
        auto pos=line.find_first_not_of(" \t\r");
        if(pos==string::npos || line[pos]=='#')continue;
        replace(line.begin(),line.end(),',',' ');
        istringstream ss(line);
        res.emplace_back(); string s;
        while(ss>>s)res.back().push_back(s);
    }
    return res;
}
IV ints(const vector<string>& row){
    IV r;
    for(const auto& v:row)r.push_back(stoi(v));
    return r;
}
struct Trip{
    IV s,a,d;
    int r=-1;
    int start()const{return s.front();}
    int end()const{return s.back();}
    int dep()const{return d.front();}
    int ready()const{return d.back()+waitMin;}
    Edge edge(int i)const{return {s[i],s[i+1]};}
    int minutes(int i)const{return a[i+1]-d[i];}
};
struct Route{
    string name;
    IV trips;
    int fleet=0;
    map<int,int> starts,ends;
};
struct Day{
    int n,F;
    vector<Trip> t;
    vector<Route> lines;
    set<int> stations;
    map<int,double> out,back;
    map<Edge,double> km,price;
    vector<Edge> links;
    set<int> first,last;
    set<Edge> arcs;
    double day,night,bat,band,perkm,rate,wrate,eta,eff;
    int minB,maxB;
    Day(int nn,int ff,bool ea,const string& scenario="base"):n(nn),F(ff){
        string base="data/R"+to_string(n)+"_N5_data/";
        auto g=readRows(base+"globalCfg.txt");
        day=stod(g[0][0]);night=stod(g[0][1]);bat=stod(g[0][2]);
        band=round(1e10*(stod(g[0][3])-stod(g[0][4])))/1e10;
        minB=stoi(g[0][5]);maxB=stoi(g[0][6]);perkm=stod(g[2][0]);
        rate=stod(g[4][0]);wrate=stod(g[4][2]);eta=stod(g[5][0]);eff=stod(g[5][2]);
        require(minB==50 && maxB==600 && stoi(g[1][2])==1,"Unexpected battery or clock");
        for(int i=8;i<countOf(g);i++){stations.insert(stoi(g[i][0]));require(stoi(g[i][1])==C,"plug count");}
        for(auto& row:readRows(base+"linkDistance.txt"))km[{stoi(row[0]),stoi(row[1])}]=stod(row[2]);
        base+=scenario+"/";
        auto s=readRows(base+"tripStations.txt"),a=readRows(base+"tripArrTimes.txt"),d=readRows(base+"tripDepTimes.txt");
        map<Edge,int> score;
        for(int i=0;i<countOf(s);i++){
            t.push_back({ints(s[i]),ints(a.at(i)),ints(d.at(i))});
            const Trip& v=t.back();
            for(int j=0;j<countOf(v.s)-1;j++)score[v.edge(j)]+=v.minutes(j);
        }
        for(auto& x:score)links.push_back(x.first);
        stable_sort(links.begin(),links.end(),[&](Edge u,Edge v){return score.at(u)>score.at(v);});
        require(F<=countOf(links),"not enough roads");links.resize(F);
        for(Edge e:links)price[e]=stod(g[6][2])*km.at(e)+60*stod(g[6][3])*wrate;
        auto cfg=readRows(base+"scenarioMiscCfg.txt");int buses=stoi(cfg[2][0]);
        auto names=cfg.at(cfg.size()-2);
        require(countOf(names)==n,"network size");
        lines.resize(n);
        for(int i=0;i<n;i++)lines[i].name=names[i];
        set<int> f0,l0;set<Edge> a0;
        for(int b=0;b<buses;b++){
            int r=stoi(cfg.back().at(b));auto& route=lines.at(r);++route.fleet;
            IV chain=ints(cfg.at(b+5));
            int s0=t.at(chain.front()).start(),s1=t.at(chain.back()).end();
            route.starts[s0]++;route.ends[s1]++;
            auto save=[](map<int,double>& tab,int at,double val){
                require(abs(tab.emplace(at,val).first->second-val)<1e-8,"depot leg mismatch");
            };
            save(out,s0,perkm*stod(cfg[0][b]));save(back,s1,perkm*stod(cfg[1][b]));
            f0.insert(chain.front());l0.insert(chain.back());
            int prev=-1;
            for(int i:chain){
                require(t.at(i).r<0,"duplicate trip");
                t[i].r=r;route.trips.push_back(i);
                if(prev>=0)a0.emplace(prev,i);
                prev=i;
            }
        }
        require(countOf(a0)+buses==countOf(t),"trip count");
        if(ea){first=f0;last=l0;arcs=a0;return;}
        // At a tight prefix every ready predecessor must already have been used.
        for(auto& line:lines){
            map<int,vector<Edge>> arrivals,departures;
            for(int i:line.trips){
                arrivals[t[i].end()].emplace_back(t[i].ready(),i);
                departures[t[i].start()].emplace_back(t[i].dep(),i);
            }
            require(arrivals.size()==departures.size(),"unpaired terminals");
            for(auto& [station,dem]:departures){
                auto& sup=arrivals.at(station);
                sort(dem.begin(),dem.end());sort(sup.begin(),sup.end());
                int required=0,nd=0,na=0;
                IV tight;
                for(auto [time,j]:dem){
                    while(nd<countOf(dem)&&dem[nd].first<=time)nd++;
                    while(na<countOf(sup)&&sup[na].first<=time)na++;
                    if(nd-na>required){required=nd-na;tight.clear();}
                    if(nd-na==required)tight.push_back(time);
                }
                require(required==(line.starts.count(station)?line.starts.at(station):0),"fleet bound");
                if(required)for(auto [time,j]:dem)if(time<=tight.front())first.insert(j);
                for(auto [time,i]:sup){
                    auto it=lower_bound(tight.begin(),tight.end(),time);
                    if(it==tight.end())last.insert(i);
                    for(auto [dep,j]:dem)if(dep>=time && (it==tight.end()||dep<=*it))arcs.emplace(i,j);
                }
            }
        }
        for(int i:f0)require(first.count(i)!=0,"pruned EA start");
        for(int i:l0)require(last.count(i)!=0,"pruned EA end");
        for(Edge e:a0)require(arcs.count(e)!=0,"pruned EA edge");
    }
};
