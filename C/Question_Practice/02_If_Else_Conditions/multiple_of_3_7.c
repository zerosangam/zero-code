#include <stdio.h>

int main()
{
    printf(" Enter number \n");
    int n;
    scanf("%d", &n);
    if (n%3==0 || n%7==0)
    {
       printf("yes this number is dividual by 3 or 7\n");
    }else
       printf("NO this number is no dividual by 3 or 7\n");

    

    return 0;
}