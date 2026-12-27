#include <stdio.h>
int squre(int a)
{
    if (a%2==0)
    {
        return 1;
    }
    else
        return 0;
}

int main()
{
    int a;
    printf("Enter i number : \n");
    scanf("%d", &a);
    if (squre(a)==1)
    {
        printf("Even 1 \n");
    }else
        printf("Odd 0 \n");
    
    // printf("%d \n", squre(a));

    return 0;
}